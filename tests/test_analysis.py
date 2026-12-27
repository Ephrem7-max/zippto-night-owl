"""Regression/invariance checks against the real cleaned Zippto dataset."""
from __future__ import annotations
import json,sqlite3,sys
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from analyze import parse_ist
D=ROOT/'data'/'processed'

def test_midnight_timezone_boundary():
    # 18:30 UTC on September 27 is exactly 00:00 IST on launch date.
    x=pd.Series(['2026-09-27T18:30:00Z','2026-09-27 23:59:59','2026-09-27T22:29:59Z'])
    origin=pd.Series(['legacy_pos','app','legacy_pos'])
    actual=parse_ist(x,origin)
    assert actual.iloc[0] == pd.Timestamp('2026-09-28 00:00:00')
    assert actual.iloc[1] == pd.Timestamp('2026-09-27 23:59:59')
    assert actual.iloc[2] == pd.Timestamp('2026-09-28 03:59:59')

def test_row_count_reconciliation():
    q=json.loads((D/'quality_audit.json').read_text())
    assert q['raw_rows']-q['duplicate_rows_removed']==q['after_dedup_rows']
    assert q['after_dedup_rows']-q['test_rows_removed_after_dedup']==q['after_test_exclusion_rows']
    assert q['after_test_exclusion_rows']-q['non_delivered_cancelled_rows']-q['refund_rows_after_cleaning']==q['clean_delivered_orders']
    assert q['raw_utc_rows']==102224
    assert q['duplicate_rows_removed']==3702
    assert q['clean_delivered_orders']==316981
    assert q['unmatched_refund_order_ids']==0

def test_night_store_cost_including_empty_calendar():
    cal=pd.read_csv(D/'store_night_calendar.csv')
    clean=pd.read_csv(D/'clean_orders.csv.gz',usecols=['order_id','post_launch','is_night','night_store_cost'])
    q=json.loads((D/'quality_audit.json').read_text())
    assert len(cal)==16*56
    assert cal.store_id.nunique()==16
    assert abs(cal.store_fixed_cost.sum()-(clean.night_store_cost.sum()))<0.01
    assert np.isclose(q['fixed_store_cost_inr'],2060800)
    assert clean.loc[~(clean.is_night.eq(1)&clean.post_launch.eq(1)),'night_store_cost'].sum()==0

def test_all_twelve_sql_answers_execute_and_match_cached():
    cached=json.loads((D/'answers.json').read_text())
    assert len(cached)==12
    with sqlite3.connect(D/'zippto.sqlite') as cx:
        for item in cached:
            got=pd.read_sql_query(item['query'],cx).to_dict('records')
            assert got==item['result'],f"Q{item['question']} changed unexpectedly"

def test_source_dimensions_and_night_window():
    cols=['order_id','city_clean','hour','is_night','week_index','post_launch','created_ist','refund_gmv','net_gmv','gmv','contribution_margin','variable_cm','night_store_cost']
    d=pd.read_csv(D/'clean_orders.csv.gz',usecols=cols)
    assert d.order_id.is_unique
    assert set(d.city_clean)=={'Bengaluru','Mumbai','Hyderabad','Gurugram'}
    assert (d.hour.lt(4) == d.is_night.eq(1)).all()
    assert d.week_index.between(1,16).all()
    assert (d.created_ist.ge('2026-09-28')==d.post_launch.eq(1)).all()
    assert np.allclose(d.gmv-d.refund_gmv,d.net_gmv,atol=1e-4)
    assert np.allclose(d.variable_cm-d.night_store_cost,d.contribution_margin,atol=1e-4)

def test_trial_denominator_and_night_orders():
    u=pd.read_csv(D/'experiment_users.csv.gz')
    t=u.groupby('experiment_group').agg(users=('customer_id','size'),orders=('night_orders','sum'))
    assert t.loc['free_delivery','users']==21098
    assert t.loc['control','users']==20902
    assert t.loc['free_delivery','orders']==15754
    assert t.loc['control','orders']==13589
    assert u.customer_id.is_unique
    assert (u.night_orders>=0).all()
