"""Reproducible Zippto Night Owl analysis. Run from the repository root.

Definitions: IST, night 00:00-03:59, delivered orders after dedupe/test exclusion.
Refund transactions are negative GMV lines attached to their delivered order roots.
Night store fixed costs include every enabled store * every night since launch,
including zero-order store-nights.
"""
from __future__ import annotations
import json
import math
import sqlite3
from datetime import timedelta
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
LAUNCH = pd.Timestamp("2026-09-28 00:00:00")
DAY0 = pd.Timestamp("2026-08-03 00:00:00")
MARGIN_ON_GOODS = None
CITY_ALIASES = {
    "bengaluru":"Bengaluru", "bangalore":"Bengaluru", "blr":"Bengaluru",
    "mumbai":"Mumbai", "bombay":"Mumbai", "gurugram":"Gurugram",
    "gurgaon":"Gurugram", "hyderabad":"Hyderabad", "hyd":"Hyderabad"
}

def require_columns(df, names, label):
    miss = set(names) - set(df)
    if miss: raise ValueError(f"{label}: missing {sorted(miss)}")


def parse_ist(series: pd.Series, source: pd.Series) -> pd.Series:
    # Use source_system AND ISO Z; ISO Z indicates UTC.
    utc_mask = series.astype(str).str.endswith("Z")
    assert (utc_mask == source.eq("legacy_pos")).all(), "Unexpected timestamp format/source"
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if utc_mask.any():
        u = pd.to_datetime(series.loc[utc_mask], utc=True, errors="raise")
        out.loc[utc_mask] = u.dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    if (~utc_mask).any():
        # App times are naive *local* IST, do not apply UTC offset again.
        out.loc[~utc_mask] = pd.to_datetime(series.loc[~utc_mask], errors="raise")
    return out


def boot_ratio_difference(u, group, numer, denom, reps=900, seed=2026):
    """Cluster bootstrap (user is unit), ratio of summed user values; unadjusted ITT."""
    rng = np.random.default_rng(seed)
    vals = {}
    for label in ["free_delivery", "control"]:
        g = u.loc[u.experiment_group.eq(label), [numer, denom]].to_numpy(float)
        vals[label] = g
    a, b = vals['free_delivery'], vals['control']
    def est(arr): return arr[:,0].sum()/arr[:,1].sum() if arr[:,1].sum() else float('nan')
    ar, br = est(a), est(b)
    diffs=[]; lifts=[]
    for _ in range(reps):
        ar_i = est(a[rng.integers(0,len(a),len(a))]); br_i=est(b[rng.integers(0,len(b),len(b))])
        diffs.append(ar_i-br_i)
        lifts.append(100*(ar_i/br_i-1) if br_i>0 else np.nan)
    diffs=np.asarray(diffs); lifts=np.asarray(lifts)
    diffs=diffs[np.isfinite(diffs)]; lifts=lifts[np.isfinite(lifts)]
    p = (1+sum(np.sign(diffs) != np.sign(ar-br)))/(1+len(diffs)) * 2
    # Delta-method cluster-robust test uses one independent randomized user per row.
    za = (a[:,0] - ar*a[:,1]) / np.mean(a[:,1])
    zb = (b[:,0] - br*b[:,1]) / np.mean(b[:,1])
    se = float(np.sqrt(np.var(za,ddof=1)/len(a) + np.var(zb,ddof=1)/len(b)))
    normal_p = float(2*stats.norm.sf(abs((ar-br)/se))) if se else None
    return {
        'free':float(ar), 'control':float(br), 'diff':float(ar-br),
        'lift_pct':float(100*(ar/br-1)) if br>0 else None,
        'diff_ci95':[float(x) for x in np.percentile(diffs,[2.5,97.5])],
        'lift_ci95_pct':[float(x) for x in np.percentile(lifts,[2.5,97.5])] if len(lifts) else None,
        # Bootstrap sign-based two-sided p approximation; floor is ~2/(B+1).
        'bootstrap_p_approx':float(min(1,p)),
        'cluster_normal_p':normal_p, 'cluster_se_diff':se,
        'reps':reps
    }


def process():
    PROCESSED.mkdir(exist_ok=True,parents=True)
    REPORTS.mkdir(exist_ok=True,parents=True)
    raw = pd.read_csv(RAW/'orders.csv.gz',low_memory=False)
    customers = pd.read_csv(RAW/'customers.csv')
    stores = pd.read_csv(RAW/'stores.csv')
    experiment = pd.read_csv(RAW/'experiment_assignment.csv')
    rider_table = pd.read_csv(RAW/'cost_rider_by_hour.csv')
    cost = json.loads((RAW/'cost_sheet.json').read_text())
    margin_rate=cost['gross_margin_on_goods']; packaging=cost['packaging_cost_per_order']
    store_cost=cost['night_store_cost_per_store_per_night_inr']
    require_columns(raw,['order_id','customer_id','store_id','city','created_at','source_system','status','gmv','discount','delivery_fee','promised_minutes','delivered_minutes','is_test'],'orders')
    assert raw.order_id.notna().all() and raw.store_id.notna().all()
    assert not experiment.customer_id.duplicated().any()
    nraw=len(raw)
    utcraw=int(raw.created_at.astype(str).str.endswith('Z').sum())
    invalid_raw_timestamps=int(raw.created_at.isna().sum())
    # Do timestamp cleanup before deduplication: same order can appear as IST and UTC.
    raw['created_ist'] = parse_ist(raw.created_at, raw.source_system)
    raw['city_standard'] = raw.city.astype(str).str.strip().str.lower().map(CITY_ALIASES)
    if raw.city_standard.isna().any():raise ValueError('Unknown city spellings')
    city_fixes=int(raw.city.ne(raw.city_standard).sum())
    exact_raw_duplicate_rows=int(raw.drop(columns=['created_ist','city_standard']).duplicated().sum())
    raw['is_refund'] = raw.status.eq('REFUNDED')
    raw['parent_order_id'] = raw.order_id.where(~raw.is_refund,raw.order_id.str.removesuffix('-R'))
    # Keep app record if present, otherwise UTC legacy. Economic fields are invariant
    # across duplicate IDs (verified below), so row preference does not affect totals.
    economic=['customer_id','store_id','status','gmv','discount','delivery_fee','promised_minutes','delivered_minutes','is_test']
    assert raw.groupby('order_id')[economic].nunique(dropna=False).max().max()==1, "Conflicting duplicate fields"
    raw['_source_priority'] = raw.source_system.ne('app').astype(int)
    unique = raw.sort_values(['order_id','_source_priority'],kind='stable').drop_duplicates('order_id',keep='first').copy()
    dup_removed=nraw-len(unique)
    test_removed=int(unique.is_test.sum())
    city_fixes_after_dedup=int(unique.city.ne(unique.city_standard).sum())
    utc_after_dedup=int(unique.source_system.eq('legacy_pos').sum())
    prod=unique.loc[~unique.is_test].copy()
    counts_by_status=prod.status.value_counts().to_dict()
    refunds=prod.loc[prod.is_refund].copy()
    base=prod.loc[prod.status.eq('DELIVERED')].copy()
    refunded_orders=refunds.groupby('parent_order_id',as_index=False).agg(refund_gmv=('gmv',lambda s:-s.sum()))
    unmatched=int((~refunded_orders.parent_order_id.isin(base.order_id)).sum())
    if unmatched: raise ValueError(f'{unmatched} refunds lack a delivered parent')
    # Original order carries its own placement time; refund line time is *not* order time.
    base=base.merge(refunded_orders,left_on='order_id',right_on='parent_order_id',how='left',validate='one_to_one')
    base['refund_gmv'] = base.refund_gmv.fillna(0.)
    base.drop(columns=['parent_order_id_y','parent_order_id_x'],errors='ignore',inplace=True)
    base=base.rename(columns={'city_standard':'city_clean'})
    base['hour'] = base.created_ist.dt.hour
    base['date_ist'] = base.created_ist.dt.normalize()
    base['week_index'] = ((base.date_ist-DAY0).dt.days//7+1).astype(int)
    base['post_launch'] = base.created_ist.ge(LAUNCH)
    base['is_night'] = base.hour.lt(4)
    base['hour_band'] = np.select([base.hour.lt(4),base.hour.lt(6),base.hour.lt(22)],['00-04 night','04-06 shoulder','06-22 day'],default='22-24 shoulder')
    base['on_time'] = base.delivered_minutes.le(base.promised_minutes)
    base['net_gmv'] = base.gmv-base.refund_gmv
    base['net_revenue'] = margin_rate*(base.gmv-base.discount-base.refund_gmv)+base.delivery_fee
    base['rider_cost'] = base.hour.map(rider_table.set_index('hour').rider_cost_per_order)
    if base.rider_cost.isna().any():raise ValueError('Missing rider costs')
    base['packaging_cost'] = packaging
    base['night_store_cost']=0.0
    base['variable_cm'] = base.net_revenue-base.rider_cost-base.packaging_cost
    stores=stores.copy()
    stores['city_clean']=stores.city.astype(str).str.strip().str.lower().map(CITY_ALIASES)
    store_map=stores.set_index('store_id')
    assert base.store_id.isin(stores.store_id).all()
    assert base.merge(stores[['store_id','city_clean']],on='store_id').eval('city_clean_x == city_clean_y').all(), 'City does not match store master'
    # The all-16-week dataset ends 2026-11-22 IST; cost exactly 8 weeks from launch.
    end_exclusive=LAUNCH+pd.Timedelta(weeks=8)
    assert base.loc[base.post_launch,'created_ist'].lt(end_exclusive).all()
    dates=pd.date_range(LAUNCH, end_exclusive-pd.Timedelta(days=1),freq='D')
    enabled=stores.loc[stores.night_enabled,['store_id','city_clean']].copy()
    calendar=enabled.merge(pd.DataFrame({'date_ist':dates}),how='cross')
    calendar['week_index']=((calendar.date_ist-DAY0).dt.days//7+1).astype(int)
    night_mask=base.post_launch & base.is_night
    night=base.loc[night_mask,['order_id','store_id','city_clean','date_ist','week_index']].copy()
    assert night.store_id.isin(enabled.store_id).all(), 'Night orders at disabled stores'
    by_store=night.groupby(['store_id','date_ist'],as_index=False).agg(n_orders=('order_id','size'))
    calendar=calendar.merge(by_store,on=['store_id','date_ist'],how='left',validate='one_to_one')
    calendar['n_orders']=calendar.n_orders.fillna(0).astype(int)
    calendar['store_fixed_cost']=store_cost
    calendar['is_empty']=calendar.n_orders.eq(0)
    # Per-order allocation for occupied store-nights; empty-store-nights cannot be
    # divided by zero, so reallocate their full cost to same-city, same-week night orders.
    store_order_count=by_store.set_index(['store_id','date_ist']).n_orders
    night_store_n=night.set_index(['store_id','date_ist']).index.map(store_order_count)
    assert pd.notna(night_store_n).all()
    night_cost_occupied=store_cost/np.asarray(night_store_n,dtype=float)
    empty_cost=calendar.loc[calendar.is_empty].groupby(['city_clean','week_index']).store_fixed_cost.sum()
    city_week_volume=night.groupby(['city_clean','week_index']).order_id.size()
    pooled=(empty_cost/city_week_volume).fillna(0)
    if not set(empty_cost.index).issubset(set(city_week_volume.index)):
        raise ValueError('A whole city-week has empty night demand: cannot allocate fixed cost')
    additional=night.set_index(['city_clean','week_index']).index.map(pooled).fillna(0)
    base.loc[night_mask,'night_store_cost']=night_cost_occupied+np.asarray(additional)
    base['contribution_margin']=base.variable_cm-base.night_store_cost
    expected_nights=len(calendar); expected_cost=expected_nights*store_cost
    assigned_cost=base.night_store_cost.sum()
    assert np.isclose(expected_cost,assigned_cost,atol=.01), (expected_cost,assigned_cost)
    # Save CSV dates in ISO string form for portability and SQLite query compatibility.
    exp=experiment[['customer_id','experiment_group']].copy()
    assert exp.experiment_group.isin(['control','free_delivery']).all()
    exp_map=exp.set_index('customer_id').experiment_group
    base['experiment_group']=base.customer_id.map(exp_map)
    assert base.experiment_group.notna().all()
    b=base[['order_id','customer_id','store_id','rider_id','city_clean','created_ist','date_ist','week_index','post_launch','is_night','hour','hour_band','experiment_group','gmv','discount','delivery_fee','promo_code','promised_minutes','delivered_minutes','on_time','refund_gmv','net_gmv','net_revenue','rider_cost','packaging_cost','night_store_cost','variable_cm','contribution_margin']].copy()
    # Native ISO sortable timestamps for SQLite; bool become int.
    b['created_ist']=b.created_ist.dt.strftime('%Y-%m-%d %H:%M:%S')
    b['date_ist']=b.date_ist.dt.strftime('%Y-%m-%d')
    for col in ['post_launch','is_night','on_time']:b[col]=b[col].astype(int)
    b.to_csv(PROCESSED/'clean_orders.csv.gz',index=False,compression='gzip',float_format='%.7f')
    calendar['date_ist']=calendar.date_ist.dt.strftime('%Y-%m-%d')
    calendar.to_csv(PROCESSED/'store_night_calendar.csv',index=False)
    # SQL database is an explicit, independently queryable artifact for validation.
    database=PROCESSED/'zippto.sqlite'
    if database.exists():database.unlink()
    con=sqlite3.connect(database)
    b.to_sql('clean_orders',con,index=False,chunksize=8000)
    exp.to_sql('experiment_assignment',con,index=False)
    stores.to_sql('stores',con,index=False)
    calendar.to_sql('store_night_calendar',con,index=False)
    qa={
        'raw_rows':nraw,'raw_utc_rows':utcraw,'raw_ist_rows':int(nraw-utcraw),
        'raw_city_alias_rows':city_fixes,
        'raw_timestamp_nulls':invalid_raw_timestamps,
        'duplicate_rows_removed':int(dup_removed),
        'exact_raw_duplicate_rows':exact_raw_duplicate_rows,
        'duplicate_alias_or_system_rows':int(dup_removed-exact_raw_duplicate_rows),
        'canonical_city_fix_rows_after_dedup':city_fixes_after_dedup,
        'utc_rows_remaining_after_dedup_before_timezone_conversion':utc_after_dedup,
        'raw_test_rows':int(raw.is_test.sum()),
        'after_dedup_rows':len(unique),'test_rows_removed_after_dedup':test_removed,
        'after_test_exclusion_rows':len(prod),'non_delivered_cancelled_rows':int(counts_by_status.get('CANCELLED',0)),
        'refund_rows_after_cleaning':len(refunds),'refund_order_parents':len(refunded_orders),
        'unmatched_refund_order_ids':unmatched,
        'clean_delivered_orders':len(b),
        'after_launch_delivered_orders':int(b.post_launch.sum()),
        'night_delivered_orders_since_launch':int((b.post_launch*b.is_night).sum()),
        'store_nights_billed':int(expected_nights),
        'zero_order_store_nights':int(calendar.is_empty.sum()),
        'fixed_store_cost_inr':float(expected_cost),
        'allocated_store_cost_inr':float(assigned_cost),
        'experiment_assigned_users':len(exp),
        'first_order_ist':str(base.created_ist.min()), 'last_order_ist':str(base.created_ist.max())
    }
    pd.DataFrame({'metric':list(qa),'value':list(qa.values())}).to_sql('quality_audit',con,index=False)
    con.executescript('CREATE INDEX idx_orders_ist ON clean_orders(created_ist); CREATE INDEX idx_orders_citynight ON clean_orders(city_clean,is_night); CREATE INDEX idx_orders_user ON clean_orders(customer_id);')
    con.commit()
    con.close()
    (PROCESSED/'quality_audit.json').write_text(json.dumps(qa,indent=2))

    # Experiment: complete assigned-user denominator, including zero-order users.
    post=b[b.post_launch.eq(1)]
    pn=post[post.is_night.eq(1)].copy()
    per=pn.groupby('customer_id').agg(night_orders=('order_id','size'),night_gmv=('gmv','sum'),night_cm=('contribution_margin','sum'),night_variable_cm=('variable_cm','sum'),night_fee=('delivery_fee','sum')).reset_index()
    cohort=exp.merge(per,on='customer_id',how='left')
    for c in ['night_orders','night_gmv','night_cm','night_variable_cm','night_fee']:cohort[c]=cohort[c].fillna(0.)
    # Bonus causal check: did the night fee assignment change daytime orders?
    day_by_user=post.loc[post.is_night.eq(0)].groupby('customer_id',as_index=False).agg(day_orders=('order_id','size'),day_variable_cm=('variable_cm','sum'))
    cohort=cohort.merge(day_by_user,on='customer_id',how='left',validate='one_to_one')
    cohort[['day_orders','day_variable_cm']]=cohort[['day_orders','day_variable_cm']].fillna(0)
    cohort['n_users']=1
    cohort['converted']=(cohort.night_orders>=1).astype(int)
    pre=b[b.post_launch.eq(0)].groupby('customer_id').agg(pre_orders=('order_id','size'),pre_gmv=('gmv','sum')).reset_index()
    cohort=cohort.merge(pre,on='customer_id',how='left').fillna({'pre_orders':0,'pre_gmv':0})
    customer_cities=customers[['customer_id','city','signup_date']].copy()
    cohort=cohort.merge(customer_cities,on='customer_id',how='left')
    assert cohort.city.notna().all()
    cohort['signup_date']=pd.to_datetime(cohort.signup_date)
    cohort['account_age_at_launch_days']=(LAUNCH-cohort.signup_date).dt.days
    cohort.to_csv(PROCESSED/'experiment_users.csv.gz',index=False,compression='gzip')

    metrics={
        'conversion':('converted','n_users'),
        'night_orders_per_assigned_user':('night_orders','n_users'),
        'night_orders_per_night_buyer':('night_orders','converted'),
        'night_aov':('night_gmv','night_orders'),
        'night_cm_per_assigned_user':('night_cm','n_users'),
        'night_variable_cm_per_assigned_user':('night_variable_cm','n_users'),
        'night_fee_per_assigned_user':('night_fee','n_users'),
        'day_orders_per_assigned_user':('day_orders','n_users'),
        'day_variable_cm_per_assigned_user':('day_variable_cm','n_users')
    }
    experiment_stats={k:boot_ratio_difference(cohort,'experiment_group',*v,seed=2026+i) for i,(k,v) in enumerate(metrics.items())}
    # Statistical randomization audit: chi-square city; pre-period activity standardized mean difference.
    city_balance=pd.crosstab(cohort.city,cohort.experiment_group)
    chi=stats.chi2_contingency(city_balance)
    treatment=cohort[cohort.experiment_group.eq('free_delivery')]
    control=cohort[cohort.experiment_group.eq('control')]
    def balance_measure(col):
        a=treatment[col].to_numpy(float); c=control[col].to_numpy(float)
        smd=(a.mean()-c.mean())/np.sqrt((a.var(ddof=1)+c.var(ddof=1))/2)
        return {'treatment_mean':float(a.mean()),'control_mean':float(c.mean()),'standardized_difference':float(smd),'welch_p':float(stats.ttest_ind(a,c,equal_var=False).pvalue)}
    balance={'city_chi2_p':float(chi.pvalue),'counts_by_city_group':city_balance.to_dict(),'pre_orders':balance_measure('pre_orders'),'pre_gmv':balance_measure('pre_gmv'),'account_age_days':balance_measure('account_age_at_launch_days')}
    # Early weeks 1-2 versus last weeks 7-8; per-user difference in weekly volume.
    pn['launch_week']=pn.week_index-8
    weekly_groups=pn.groupby(['launch_week','experiment_group']).agg(orders=('order_id','size'),gmv=('gmv','sum'),cm=('contribution_margin','sum')).reset_index()
    size=cohort.experiment_group.value_counts()
    weekly_groups['assigned_users']=weekly_groups.experiment_group.map(size)
    weekly_groups['orders_per_user']=weekly_groups.orders/weekly_groups.assigned_users
    weekly_groups.to_csv(PROCESSED/'experiment_weekly.csv',index=False)
    temp=pn.groupby(['customer_id','launch_week']).size().unstack('launch_week',fill_value=0).reindex(columns=list(range(1,9)),fill_value=0)
    temp['early']=temp[[1,2]].sum(axis=1);temp['late']=temp[[7,8]].sum(axis=1)
    cohort2=cohort[['customer_id','experiment_group']].merge(temp[['early','late']],left_on='customer_id',right_index=True,how='left').fillna({'early':0,'late':0})
    cohort2['late_minus_early']=cohort2.late-cohort2.early
    a=cohort2.loc[cohort2.experiment_group.eq('free_delivery'),'late_minus_early'].to_numpy(float)
    c=cohort2.loc[cohort2.experiment_group.eq('control'),'late_minus_early'].to_numpy(float)
    novelty_diff=float(a.mean()-c.mean()); novelty_se=float(np.sqrt(a.var(ddof=1)/len(a)+c.var(ddof=1)/len(c)))
    novelty={'diff_in_diff_per_assigned_user_last2_vs_first2':novelty_diff,
             'ci95':[novelty_diff-1.96*novelty_se,novelty_diff+1.96*novelty_se],
             'p_value':float(2*stats.norm.sf(abs(novelty_diff/novelty_se))),
             'early_treatment_per_user':float(cohort2.loc[cohort2.experiment_group.eq('free_delivery'),'early'].mean()),
             'early_control_per_user':float(cohort2.loc[cohort2.experiment_group.eq('control'),'early'].mean()),
             'late_treatment_per_user':float(cohort2.loc[cohort2.experiment_group.eq('free_delivery'),'late'].mean()),
             'late_control_per_user':float(cohort2.loc[cohort2.experiment_group.eq('control'),'late'].mean())}
    # Bonus observational cross-order co-movement, not causal due to selection.
    postday=post[post.is_night.eq(0)].groupby('customer_id').order_id.size()
    preday=b[(b.post_launch.eq(0)) & (b.is_night.eq(0))].groupby('customer_id').order_id.size()
    co=cohort[['customer_id','city','night_orders']].copy()
    co['day_pre_8wk']=co.customer_id.map(preday).fillna(0)
    co['day_post_8wk']=co.customer_id.map(postday).fillna(0)
    co['night_buyer']=co.night_orders.gt(0)
    day_cohort=co.groupby('night_buyer').agg(users=('customer_id','size'),pre_day_per_user=('day_pre_8wk','mean'),post_day_per_user=('day_post_8wk','mean')).reset_index()
    day_cohort['post_minus_pre_day']=day_cohort.post_day_per_user-day_cohort.pre_day_per_user
    day_cohort.to_csv(PROCESSED/'day_crossover.csv',index=False)
    # Bonus simple 4 week city-level forecast, explicit limited-sample limitations.
    hist=pn.groupby(['city_clean','launch_week']).order_id.size().rename('orders').reset_index()
    predictions=[]
    for city,g in hist.groupby('city_clean'):
        y=g.set_index('launch_week').orders.reindex(range(1,9),fill_value=0).to_numpy(float)
        # Conservative flat baseline: latest 4 week mean (avoids unstable 8 point trend fit).
        level=y[-4:].mean(); s=max(1.,y[-4:].std(ddof=1))
        for w in range(9,13):
            forecast=float(level)
            # Wide ~95% empirical uncertainty from recent weekly variation and count noise.
            half=1.96*math.sqrt(s*s+max(1,level))
            predictions.append({'city_clean':city,'launch_week':w,'predicted_night_orders':forecast,
                                'lower_approx95':float(max(0,forecast-half)),'upper_approx95':float(forecast+half),
                                'method':'last-4-week moving average + empirical weekly scatter'})
    pd.DataFrame(predictions).to_csv(PROCESSED/'night_forecast.csv',index=False)
    # Main aggregate breakdowns for report/graphs.
    gr=post.groupby(['city_clean','hour_band'],observed=True).agg(orders=('order_id','size'),gmv=('gmv','sum'),refund_gmv=('refund_gmv','sum'),discount=('discount','sum'),delivery_fee=('delivery_fee','sum'),net_revenue=('net_revenue','sum'),rider_cost=('rider_cost','sum'),packaging_cost=('packaging_cost','sum'),night_store_cost=('night_store_cost','sum'),cm=('contribution_margin','sum'),on_time=('on_time','sum')).reset_index()
    gr['cm_per_order']=gr.cm/gr.orders
    gr.to_csv(PROCESSED/'margin_city_hour_band.csv',index=False)
    by_night=post.groupby('is_night').agg(orders=('order_id','size'),gmv=('gmv','sum'),net_gmv=('net_gmv','sum'),refund_gmv=('refund_gmv','sum'),discount=('discount','sum'),delivery_fee=('delivery_fee','sum'),net_revenue=('net_revenue','sum'),rider_cost=('rider_cost','sum'),packaging_cost=('packaging_cost','sum'),night_store_cost=('night_store_cost','sum'),cm=('contribution_margin','sum'),on_time=('on_time','sum'),unique_customers=('customer_id','nunique')).reset_index()
    by_night['cm_per_order']=by_night.cm/by_night.orders
    by_night['aov']=by_night.gmv/by_night.orders
    by_night['refund_rate_pct']=100*by_night.refund_gmv/by_night.gmv
    by_night['on_time_pct']=100*by_night.on_time/by_night.orders
    by_night.to_csv(PROCESSED/'night_day_summary.csv',index=False)
    # Sensitivity: Poisson GLM for assigned-user counts, robust sandwich SE
    # (overdispersion present, so naive Poisson SE must NOT be used).
    adj=cohort[['night_orders','experiment_group','city','pre_orders','account_age_at_launch_days']].copy()
    adj['treat']=(adj.experiment_group == 'free_delivery').astype(int)
    features=pd.get_dummies(adj[['treat','city','pre_orders','account_age_at_launch_days']],columns=['city'],drop_first=True,dtype=int)
    features=sm.add_constant(features.astype(float))
    fit=sm.GLM(adj.night_orders,features,family=sm.families.Poisson()).fit(cov_type='HC1')
    ci=fit.conf_int().loc['treat']; adjusted={'risk_ratio':float(np.exp(fit.params['treat'])),'ci95':[float(np.exp(ci.iloc[0])),float(np.exp(ci.iloc[1]))],
           'p_value':float(fit.pvalues['treat']),'covariance':'HC1 robust','covariates':['city','pre_orders','account_age_at_launch_days'],'pearson_dispersion':float(fit.pearson_chi2/fit.df_resid)}
    experiment_result={'adjusted_frequency_poisson':adjusted,'group_sizes':{str(k):int(v) for k,v in size.to_dict().items()},'metrics':experiment_stats,'balance':balance,'novelty':novelty}
    (PROCESSED/'experiment_results.json').write_text(json.dumps(experiment_result,indent=2,allow_nan=False))
    print(json.dumps(qa,indent=2))
    print('\nNight vs day\n'+by_night.to_string(index=False))
    print('\nExperiment results\n'+json.dumps(experiment_result,indent=2)[:11000])
    return qa

if __name__=='__main__':process()
