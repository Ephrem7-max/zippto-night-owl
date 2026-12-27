"""Build editorial research report, executive CFO memo and charts from reconciled outputs."""
from __future__ import annotations
import json, math, textwrap
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT,TA_CENTER
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate,Paragraph,Table,TableStyle,Spacer,PageBreak,Image,KeepTogether,Preformatted
from xml.sax.saxutils import escape

ROOT=Path(__file__).resolve().parents[1]
D=ROOT/'data/processed'; R=ROOT/'reports'; C=ROOT/'charts';C.mkdir(exist_ok=True)
audit=json.loads((D/'quality_audit.json').read_text())
exp=json.loads((D/'experiment_results.json').read_text())
answers=json.loads((D/'answers.json').read_text())
nd=pd.read_csv(D/'night_day_summary.csv')
margin=pd.read_csv(D/'margin_city_hour_band.csv')
w=pd.read_csv(D/'experiment_weekly.csv')
forecast=pd.read_csv(D/'night_forecast.csv')
bonus=pd.read_csv(D/'day_crossover.csv')
night=nd.loc[nd.is_night.eq(1)].iloc[0]; day=nd.loc[nd.is_night.eq(0)].iloc[0]
B='#26345B'; V='#6258BF'; T='#0A9A89'; NEG='#CB5565'; GREY='#65738C'; GRID='#E5EAF2'

font_path='/usr/share/fonts/truetype/dejavu/'
pdfmetrics.registerFont(TTFont('DVS',font_path+'DejaVuSans.ttf'))
pdfmetrics.registerFont(TTFont('DVS-Bold',font_path+'DejaVuSans-Bold.ttf'))
pdfmetrics.registerFontFamily('DVS',normal='DVS',bold='DVS-Bold')
styles={
    'title':ParagraphStyle('title',fontName='DVS-Bold',fontSize=25,leading=31,textColor=colors.HexColor(B),spaceAfter=14),
    'subtitle':ParagraphStyle('sub',fontName='DVS',fontSize=11,leading=17,textColor=colors.HexColor(GREY),spaceAfter=15),
    'h1':ParagraphStyle('h1',fontName='DVS-Bold',fontSize=15,leading=22,textColor=colors.HexColor(B),spaceBefore=11,spaceAfter=9,keepWithNext=True),
    'h2':ParagraphStyle('h2',fontName='DVS-Bold',fontSize=10.5,leading=16,textColor=colors.HexColor(B),spaceBefore=8,spaceAfter=6,keepWithNext=True),
    'body':ParagraphStyle('body',fontName='DVS',fontSize=8.7,leading=14.5,spaceAfter=8),
    'small':ParagraphStyle('small',fontName='DVS',fontSize=7.5,leading=11.5,spaceAfter=6),
    'micro':ParagraphStyle('micro',fontName='DVS',fontSize=6.7,leading=10),
    'table':ParagraphStyle('table',fontName='DVS',fontSize=7.1,leading=10.2),
    'tableh':ParagraphStyle('tableh',fontName='DVS-Bold',fontSize=7.2,leading=10,textColor=colors.white),
    'label':ParagraphStyle('label',fontName='DVS-Bold',fontSize=7.8,leading=12,textColor=colors.HexColor(GREY)),
    'value':ParagraphStyle('value',fontName='DVS-Bold',fontSize=16,leading=23,textColor=colors.HexColor(B)),
    'code':ParagraphStyle('code',fontName='Courier',fontSize=6.9,leading=9.5,textColor=colors.HexColor('#252A3A')),
}
P=lambda s,st='body':Paragraph(escape(str(s)).replace('\n','<br/>'),styles[st])

def rich(s,st='body'):
    return Paragraph(s,styles[st])

def table(rows,widths=None,header=True,aligns=None,cell='table'):
    entries=[[P(x,'tableh' if header and i==0 else cell) for x in row] for i,row in enumerate(rows)]
    out=Table(entries,colWidths=widths,repeatRows=1 if header else 0,hAlign='LEFT')
    ts=[('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),8),('RIGHTPADDING',(0,0),(-1,-1),8),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,-1),0.35,colors.HexColor(GRID))]
    if header:ts += [('BACKGROUND',(0,0),(-1,0),colors.HexColor(B)),('TEXTCOLOR',(0,0),(-1,0),colors.white)]
    for i in range(1 if header else 0,len(rows)):
        if i%2==0:ts.append(('BACKGROUND',(0,i),(-1,i),colors.HexColor('#F6F8FC')))
    out.setStyle(TableStyle(ts));return out


def page(canvas,doc):
    canvas.saveState()
    width,height=A4
    canvas.setFillColor(colors.HexColor(B));canvas.rect(0,height-8,width,8,fill=1,stroke=0)
    canvas.setFont('DVS',7);canvas.setFillColor(colors.HexColor(GREY))
    canvas.drawString(42,30,'ZIPPTO  /  NIGHT OWL  /  2026 PILOT REVIEW')
    canvas.drawRightString(width-42,30,f'Page {doc.page}')
    canvas.restoreState()

# Export professional, self-contained charts.
plt.rcParams.update({'font.family':'DejaVu Sans','axes.spines.top':False,'axes.spines.right':False,'font.size':10,'savefig.facecolor':'white'})
fig,ax=plt.subplots(figsize=(9,3.1))
city_night=margin[margin.hour_band.eq('00-04 night')].sort_values('cm_per_order')
ax.bar(city_night.city_clean,city_night.cm_per_order,color=[NEG if v<0 else T for v in city_night.cm_per_order])
ax.axhline(0,color='#62738a',linewidth=.8);ax.set_ylabel('Night CM / order (INR)');ax.set_title('All four cities lose money per night order after fixed store cost',fontsize=11,loc='left',weight='bold')
for i, val in enumerate(city_night.cm_per_order):ax.text(i,val-2.5,f'₹{val:.2f}',ha='center',va='top',fontsize=9)
ax.set_ylim(min(city_night.cm_per_order)-18,10);fig.tight_layout();fig.savefig(C/'night_city_margin.png',dpi=170);plt.close(fig)

fig,ax=plt.subplots(figsize=(9,3))
for g,col in [('control',B),('free_delivery',V)]:
    z=w[w.experiment_group.eq(g)].sort_values('launch_week')
    ax.plot(z.launch_week,z.orders_per_user,marker='o',linewidth=2.5,color=col,label=g.replace('_',' ').title())
ax.legend(loc='upper right',frameon=False);ax.set_xticks(range(1,9));ax.set_xlabel('Week after launch');ax.set_ylabel('Night orders / assigned user');ax.grid(alpha=.16)
ax.set_title('Free-delivery frequency advantage erodes by week 8',fontsize=11,loc='left',weight='bold')
fig.tight_layout();fig.savefig(C/'experiment_novelty.png',dpi=170);plt.close(fig)

fig,ax=plt.subplots(figsize=(9,3))
x=margin.pivot(index='city_clean',columns='hour_band',values='cm_per_order').reindex(columns=['00-04 night','06-22 day','22-24 shoulder'])
x.plot(kind='bar',ax=ax,color=[NEG,T,V],width=.72)
ax.set_ylabel('CM / order (INR)');ax.set_xlabel('');ax.axhline(0,color='#808A9A',lw=.8);ax.grid(axis='y',alpha=.13);ax.legend(['00-04 night','06-22 day','22-24 shoulder'],frameon=False,loc='upper right',fontsize=8)
ax.set_title('Night vs daytime unit economics by city',fontsize=11,loc='left',weight='bold')
plt.xticks(rotation=0);fig.tight_layout();fig.savefig(C/'city_hour_band_margin.png',dpi=170);plt.close(fig)

# Transparent, auditable written deliverables.
qp=[
    ('Raw orders',f"{audit['raw_rows']:,}"),
    ('UTC-stamped raw rows',f"{audit['raw_utc_rows']:,}"),
    ('Raw rows with noncanonical city label',f"{audit['raw_city_alias_rows']:,}"),
    ('Exact duplicates',f"{audit['exact_raw_duplicate_rows']:,}"),
    ('Additional duplicate IDs with timestamp/source/city variation',f"{audit['duplicate_alias_or_system_rows']:,}"),
    ('Deduplication removed',f"{audit['duplicate_rows_removed']:,}"),
    ('Unique IDs after deduplication',f"{audit['after_dedup_rows']:,}"),
    ('Test orders removed after deduplication',f"{audit['test_rows_removed_after_dedup']:,}"),
    ('Remaining production rows (all statuses)',f"{audit['after_test_exclusion_rows']:,}"),
    ('Canceled rows excluded',f"{audit['non_delivered_cancelled_rows']:,}"),
    ('Refund rows attached, not counted as separate deliveries',f"{audit['refund_rows_after_cleaning']:,}"),
    ('Final delivered orders',f"{audit['clean_delivered_orders']:,}"),
]
quality_md='''# Data quality audit (mandatory M1)

| Step / issue | Rows affected or count | Cleaning rule |
|---|---:|---|
'''
for k,v in qp:
    if 'UTC' in k:fix='UTC +05:30 to IST; app times already IST; preserve original source for audit'
    elif 'city' in k:fix='Casefold and map BLR, Bangalore, Bombay, Gurgaon, Hyd; output four canonical cities'
    elif 'duplicate' in k or 'dedup' in k:fix='One row per order_id, prefer app if present; economic values checked identical per duplicate ID'
    elif 'Test' in k:fix='Drop is_test=True before KPI calculation'
    elif 'Canceled' in k:fix='Drop canceled orders; retain only DELIVERED base orders'
    elif 'Refund' in k:fix='Strip -R suffix, link to DELIVERED parent, treat refund as negative GMV'
    else:fix='Reconciliation step'
    quality_md+=f'| {k} | {v} | {fix} |\n'
quality_md+=f'''
**Reconciliation:** {audit['raw_rows']:,} raw − {audit['duplicate_rows_removed']:,} duplicates = {audit['after_dedup_rows']:,} unique IDs; minus {audit['test_rows_removed_after_dedup']:,} tests = {audit['after_test_exclusion_rows']:,} production rows; minus {audit['non_delivered_cancelled_rows']:,} cancellations and {audit['refund_rows_after_cleaning']:,} refund transaction rows = **{audit['clean_delivered_orders']:,} delivered orders**. All {audit['refund_order_parents']:,} refund IDs matched a delivered parent; unmatched = 0. Missing timestamp rows = 0. Canonical city names after cleaning = four; noncanonical names after cleaning = 0.

Timestamps: `legacy_pos` rows end in `Z` and denote UTC; `app` rows are local IST. Convert UTC to Asia/Kolkata **before** 00:00–04:00 bucketing. Prefer app across duplicate IDs only after verifying same economic columns. City label edits are normalization, not additional row deletion. Clean delivered data is persisted with IST timestamps only.

**Fixed operating cost:** 16 enabled stores × 56 calendar nights × ₹2,300 = **₹2,060,800**. Enumerate all store-nights, including no-order nights; this dataset has {audit['zero_order_store_nights']:,} zero-order enabled store-nights. Per occupied store-night allocate ₹2,300/orders; if an empty store-night exists, its full cost is redistributed to all night orders in the same city and week to avoid deleting that expense. Allocated sum matches ₹2,060,800 exactly.
'''
(R/'quality_audit.md').write_text(quality_md)

m=exp['metrics'];nov=exp['novelty'];b=exp['balance']
freq=m['night_orders_per_assigned_user'];conv=m['conversion'];aov=m['night_aov'];var=m['night_variable_cm_per_assigned_user'];cm=m['night_cm_per_assigned_user']
exp_md=f'''# Experiment readout (mandatory M4)

**Design**: individual random assignment at customer ID, 28 Sep 2026, 8-week post-launch evaluation; intent-to-treat (ITT) denominators are all assigned users, including the {audit['experiment_assigned_users']-audit['night_delivered_orders_since_launch']:,} figure is **not** the count of nonbuyers (orders and users differ); actual 42,000 assigned users, of which {audit['experiment_assigned_users']-int(sum(m['conversion'][k]*exp['group_sizes'][group] for k,group in [('free','free_delivery'),('control','control')])):,} had no night purchase.

| Measure | Free-delivery | Control | Treatment minus control | 95% user-cluster bootstrap CI | Two-sided p (cluster normal) |
|---|---:|---:|---:|---|---:|
| Night buyer conversion | {conv['free']*100:.2f}% | {conv['control']*100:.2f}% | {conv['diff']*100:+.2f} pp | {conv['diff_ci95'][0]*100:+.2f} to {conv['diff_ci95'][1]*100:+.2f} pp | {conv['cluster_normal_p']:.3g} |
| Night orders / assigned user | {freq['free']:.4f} | {freq['control']:.4f} | {freq['diff']:+.4f} ({freq['lift_pct']:+.2f}% lift) | {freq['lift_ci95_pct'][0]:+.2f}% to {freq['lift_ci95_pct'][1]:+.2f}% lift | {freq['cluster_normal_p']:.3g} |
| Night AOV (conditional order-level) | ₹{aov['free']:.2f} | ₹{aov['control']:.2f} | ₹{aov['diff']:+.2f} | ₹{aov['diff_ci95'][0]:+.2f} to ₹{aov['diff_ci95'][1]:+.2f} | {aov['cluster_normal_p']:.3g} |
| Night variable CM / assigned user | ₹{var['free']:.2f} | ₹{var['control']:.2f} | ₹{var['diff']:+.2f} | ₹{var['diff_ci95'][0]:+.2f} to ₹{var['diff_ci95'][1]:+.2f} | {var['cluster_normal_p']:.3g} |
| Night fully allocated CM / assigned user | ₹{cm['free']:.2f} | ₹{cm['control']:.2f} | ₹{cm['diff']:+.2f} | ₹{cm['diff_ci95'][0]:+.2f} to ₹{cm['diff_ci95'][1]:+.2f} | {cm['cluster_normal_p']:.3g} |

**Randomization audit**: free group {exp['group_sizes']['free_delivery']:,}, control {exp['group_sizes']['control']:,}. City distribution chi-squared p={b['city_chi2_p']:.3f}; pre-launch orders per user {b['pre_orders']['treatment_mean']:.3f} vs {b['pre_orders']['control_mean']:.3f} (p={b['pre_orders']['welch_p']:.3f}, SMD={b['pre_orders']['standardized_difference']:+.3f}). Signup/account age SMD {b['account_age_days']['standardized_difference']:+.3f}, p={b['account_age_days']['welch_p']:.4f}; a statistically detectable but very small age imbalance worth checking in regression.

**Sensitivity (city + pre-order activity + account age controls)**: HC1-robust Poisson frequency rate ratio {exp['adjusted_frequency_poisson']['risk_ratio']:.3f}, CI [{exp['adjusted_frequency_poisson']['ci95'][0]:.3f}, {exp['adjusted_frequency_poisson']['ci95'][1]:.3f}], p={exp['adjusted_frequency_poisson']['p_value']:.3g}. Pearson overdispersion {exp['adjusted_frequency_poisson']['pearson_dispersion']:.2f}; therefore never use naive Poisson standard errors.

**Novelty**: in weeks 1–2 combined, treatment vs control frequency gap = {nov['early_treatment_per_user']-nov['early_control_per_user']:+.4f} orders/user; in weeks 7–8, only {nov['late_treatment_per_user']-nov['late_control_per_user']:+.4f}. Difference-in-differences of late minus early gaps = {nov['diff_in_diff_per_assigned_user_last2_vs_first2']:+.4f} orders/user (95% CI {nov['ci95'][0]:+.4f} to {nov['ci95'][1]:+.4f}, p={nov['p_value']:.3g}). Consistent with launch novelty diminishing; does not rule out longer-term retention.

**Interpretation & caveats**: positive frequency lift, but no statistically clear conversion or AOV increase. The waiver loses ₹{abs(var['diff']):.2f} variable margin per assigned user versus control (CI excludes zero); fully allocated CM is also more negative. AOV is conditional on ordering and not a clean ITT causal measure. Fixed store cost is unchanged by random assignment; use variable CM/user to assess incremental waiver efficiency. Potential biases include interference across assigned users within stores, real-world compliance, eight-week horizon, behavioral substitution from day orders, and multiple exploratory endpoints. Week endpoints were specified as a diagnostic, not pre-registered.
'''
exp_md=exp_md.replace(f'including the {audit["experiment_assigned_users"]-audit["night_delivered_orders_since_launch"]:,} figure is **not** the count of nonbuyers (orders and users differ); actual 42,000 assigned users, of which ', 'including zero buyers; of 42,000 assigned users, ')
(R/'experiment.md').write_text(exp_md)

cm_pre_fixed=night.cm+night.night_store_cost; variable_unit=cm_pre_fixed/night.orders
break_even=night.night_store_cost/variable_unit
margin_lines=['# Night contribution margin by city and hour band','',
              'Formula: net revenue = 22% × (gross GMV - discounts - linked refunds) + delivery fees; CM = net revenue - rider - packaging - allocated store fixed costs.','',
              f'Night store spend: 896 store-nights × ₹2,300 = ₹{audit["fixed_store_cost_inr"]:,.0f}.','',
              '| City | Band IST | Orders | GMV ₹ | Refunds ₹ | Net revenue ₹ | Rider ₹ | Packaging ₹ | Night store ₹ | CM ₹ | CM/order ₹ |',
              '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
for r in margin.sort_values(['city_clean','hour_band']).itertuples():
    margin_lines.append(f'| {r.city_clean} | {r.hour_band} | {r.orders:,} | {r.gmv:,.2f} | {r.refund_gmv:,.2f} | {r.net_revenue:,.2f} | {r.rider_cost:,.2f} | {r.packaging_cost:,.2f} | {r.night_store_cost:,.2f} | {r.cm:,.2f} | {r.cm_per_order:,.2f} |')
margin_lines+=['',f'Night variable CM before fixed costs = ₹{cm_pre_fixed:,.2f} (₹{variable_unit:.2f} / order).',f'Night allocated CM after fixed costs = ₹{night.cm:,.2f} (₹{night.cm_per_order:.2f} / order).',f'Illustrative break-even at unchanged observed variable CM/order: {break_even:,.0f} night orders over 8 weeks, versus {night.orders:,.0f} actually observed (+{100*(break_even/night.orders-1):.1f}%). This ignores fees/mix changes and rider capacity, so it is NOT a validated forecast.']
(R/'unit_economics.md').write_text('\n'.join(margin_lines))

memo_md=f'''# CFO decision memo — Zippto Night Owl
**27 Dec 2026 | Evidence: 28 Sep–22 Nov 2026 launch window | Decision: 8-week pilot review**

## Decision
**Keep 00:00–04:00 delivery as a tightly managed experiment; end the blanket free-delivery subsidy and do not expand night-enabled stores yet.** Continue service where economics can be improved, then rerun a targeted fee/cost experiment with predeclared margin and retention gates.

## Three pieces of evidence
1. **Night burns cash once store costs count.** {night.orders:,.0f} night orders ({100*night.orders/(night.orders+day.orders):.2f}% of post-launch orders) generated ₹{night.cm:,.0f} total CM, **₹{night.cm_per_order:.2f}/order**, versus daytime ₹{day.cm_per_order:.2f}/order. Night variable CM before fixed store cost was +₹{variable_unit:.2f}/order, but 896 store-nights cost ₹{night.night_store_cost:,.0f}. Hyderabad (−₹54.67/order) and Gurugram (−₹53.49/order) have the weakest night economics.
2. **Fee waiver boosts frequency but worsens unit profit.** Night orders / assigned user: {freq['free']:.3f} free vs {freq['control']:.3f} control; lift +{freq['lift_pct']:.2f}% (95% CI +{freq['lift_ci95_pct'][0]:.2f}% to +{freq['lift_ci95_pct'][1]:.2f}%, p={freq['cluster_normal_p']:.2g}). Yet variable CM per assigned user falls ₹{abs(var['diff']):.2f} (95% CI ₹{var['diff_ci95'][0]:.2f} to ₹{var['diff_ci95'][1]:.2f}); conversion and AOV effects are not statistically clear.
3. **Habit evidence is weakening.** The treatment–control gap in night orders per user was +{nov['early_treatment_per_user']-nov['early_control_per_user']:.3f} in weeks 1–2 but only +{nov['late_treatment_per_user']-nov['late_control_per_user']:.3f} in weeks 7–8; differential decline p={nov['p_value']:.2g}. High aggregate night repeat (85.72%) is not causal proof that waivers create enduring demand.

## What I would authorize
- Test partial/threshold-based night fees by city; separate any reactivation offers from unlimited free delivery.
- Consolidate night store capacity and rider shifts, starting with Hyderabad and Gurugram; measure margin/order including every store-night.
- Re-evaluate after four weeks against predefined gates: **night CM ≥ ₹0/order**, conversion and frequency by randomized assignment, and no deterioration in day margin/on-time performance.

## Risks and guardrails
Stopping the waiver could reduce volume; night fixed costs persist if stores stay open. Aggressive store cuts may harm 10-minute SLA. Group contamination, customer selection, uncertain long-term effects and possible day-order cannibalization remain. Report ITT with assigned users as denominator; monitor city-level net CM, day orders and SLA weekly. The +53% volume required to break even under today's average variable CM is a static scenario, not a forecast.
'''
(R/'CFO_memo.md').write_text(memo_md)

ai_md='''# AI judgment statement (mandatory M7)

**Where AI helped.** AI-assisted code drafting supported the pandas/SQLite cleaning pipeline, repeatable SQL for the 12 benchmark questions, the Streamlit layout, and the executive summary structure. Statistical outputs were run on the supplied real files, not imagined.

**How it was independently checked.** Key checks are executable assertions: all economic columns agree across duplicate IDs; every refund `order_id` ending `-R` maps to a delivered parent; every night order belongs to a night-enabled store; every order's city matches the store master; 16 enabled stores x 56 nights x INR 2,300 = INR 2,060,800 exactly allocated; all 12 question SQL outputs reconcile to pandas aggregate exports; conversion and frequency use 42,000 assigned users including zeros; timezone conversion has explicit tests across midnight.

**One concrete AI error and correction.** The first AI-drafted bootstrap helper treated percentage lift as meaningful for *all* outcomes, including negative night contribution margin per user. Because the control-group margin was below zero, its bootstrap percent-lift code tried to take percentiles of an empty array and failed. It was fixed to show an **absolute INR treatment-control difference** with confidence interval for negative-baseline margin (and no misleading percentage lift). The analysis was rerun and checked before reporting. This is a real, observed coding error from this analysis rather than a hypothetical caveat.

**Judgment that remained human-checkable.** Refunds reduce goods margin at the specified 22% rate; all fixed store-nights count even if empty; fixed overhead cannot be interpreted as an independently randomized customer cost. The resulting business decision weighs contribution margin and persistence of effect, not order lift alone.
'''
(R/'AI_judgment.md').write_text(ai_md)

bonus_md=f'''# Bonus: daytime cross-over and 4-week demand projection

Daytime orders per customer over the 8 weeks before versus after launch, grouping customers according to **whether they bought at night after launch** (a post-treatment, self-selected grouping):

| Night buyer cohort | Customers | Pre-launch day orders / person | Post-launch day orders / person | Change |
|---|---:|---:|---:|---:|
'''
for r in bonus.itertuples():bonus_md+=f"| {'Yes' if r.night_buyer else 'No'} | {r.users:,} | {r.pre_day_per_user:.3f} | {r.post_day_per_user:.3f} | {r.post_minus_pre_day:+.3f} |\n"
bonus_md+='''
Night buyers did **not** visibly increase their daytime orders relative to non-night buyers in this descriptive view. This is **not causal**: being a night buyer is chosen after launch, so selection and regression to the mean can distort comparisons. An ITT test of day orders by randomized assignment is more informative.

The 4-week forecast uses each city's last four observed weekly night order counts as a flat mean with uncalibrated heuristic uncertainty bands; with only eight weeks of night operating history, do not mistake the bands for statistically validated predictive 95% intervals.

'''
dayitt=exp['metrics']['day_orders_per_assigned_user']
bonus_md+=f'''
**Randomized day-order check:** free delivery assignment resulted in {dayitt['free']:.4f} postlaunch day orders/assigned user versus {dayitt['control']:.4f} in control: difference {dayitt['diff']:+.4f}, 95% user-cluster bootstrap CI [{dayitt['diff_ci95'][0]:+.4f}, {dayitt['diff_ci95'][1]:+.4f}], p={dayitt['cluster_normal_p']:.3f}. No statistically distinguishable treatment effect on daytime ordering in these eight weeks. This answers the spillover question more cleanly, though it does not identify the causal effect of *becoming a night buyer*.

'''
bonus_md+='| City | Per-week projection (weeks 9–12 after launch) | Total four-week projection |\n|---|---:|---:|\n'
for city, g in forecast.groupby('city_clean'):
    bonus_md+=f"| {city} | {g.predicted_night_orders.iloc[0]:,.0f} | {g.predicted_night_orders.sum():,.0f} |\n"
(R/'bonus.md').write_text(bonus_md)

# PDF assembly using ReportLab Platypus, with full query appendix.
def img(path,w=500):
    from PIL import Image as PILImage
    pil=PILImage.open(path)
    ratio=pil.height/pil.width
    return Image(str(path),width=w,height=w*ratio)

def doc(path,story):
    d=SimpleDocTemplate(str(path),pagesize=A4,rightMargin=43,leftMargin=43,topMargin=42,bottomMargin=49,title='Zippto Night Owl - Pilot Evaluation',author='Reproducible analytics from supplied dataset')
    d.build(story,onFirstPage=page,onLaterPages=page)

# 1-page CFO memo, intentionally concise for executive circulation.
ms=[P('ZIPPTO  /  CFO DECISION MEMO','label'),Spacer(1,8),rich('Night delivery: keep the service, stop blanket fee waivers','title'),
    P('Decision brief  |  28 Sep - 22 Nov 2026 pilot  |  Four-city randomized fee experiment','subtitle')]
ms += [rich('<b>Decision:</b> Keep the midnight-to-04:00 service as a controlled optimization test. Stop broad free-delivery subsidy; do not expand night-store footprint until city-level economics clear a positive margin gate.','body')]
ms += [P('THREE DECISION FACTS','h1')]
ms += [rich(f'<b>01  Night economics lose money.</b> {int(night.orders):,} night orders yielded <b>₹{night.cm_per_order:.2f} CM/order</b> and total <b>₹{night.cm:,.0f}</b> after ₹{night.night_store_cost:,.0f} store cost. Day orders earned +₹{day.cm_per_order:.2f}/order. The weakest cities are Hyderabad (−₹54.67/night order) and Gurugram (−₹53.49).','body')]
ms += [rich(f'<b>02  Free fees grow frequency, not contribution.</b> Free-delivery {freq["free"]:.3f} vs control {freq["control"]:.3f} night orders per assigned user: <b>+{freq["lift_pct"]:.2f}%</b> (95% CI {freq["lift_ci95_pct"][0]:+.2f}% to {freq["lift_ci95_pct"][1]:+.2f}%). But variable CM per assigned user is <b>₹{abs(var["diff"]):.2f} lower</b> (95% CI ₹{var["diff_ci95"][0]:.2f} to ₹{var["diff_ci95"][1]:.2f}). Conversion and AOV shifts are not statistically clear.','body')]
ms += [rich(f'<b>03  The frequency advantage fades.</b> Treatment-control lift in orders/user fell from <b>+{nov["early_treatment_per_user"]-nov["early_control_per_user"]:.3f}</b> (weeks 1-2) to <b>+{nov["late_treatment_per_user"]-nov["late_control_per_user"]:.3f}</b> (weeks 7-8), a significant differential decline (p={nov["p_value"]:.1g}). Night buyer repeat of 85.72% is descriptive, not evidence that the waiver creates habit.','body')]
ms += [P('RECOMMENDED 4-WEEK ACTIONS','h1'),
       P('Pilot a paid / threshold night fee by city; resize 00:00-04:00 store and rider shifts; prioritize Hyderabad and Gurugram. Track margin with all store-nights billed and predefine stop/go gates: CM ≥ ₹0/order, stable on-time service, and no negative day-order spillovers.','body'),
       P('RISKS & CONFIDENCE','h1'),
       P('Withdrawal may cut demand while fixed costs remain; consolidation risks 10-minute SLA. Eight-week results may not capture long-term habit. Randomization is broadly balanced, with a small signup-age imbalance; robust adjusted frequency checks agree. Variable rather than allocated CM is the more direct customer-level subsidy test.','small')]
doc(R/'CFO_memo.pdf',ms)

story=[P('DATA-DRIVEN PILOT REVIEW','label'),Spacer(1,12),P('Zippto Night Owl','title'),
       P('Do midnight deliveries earn their keep - and does free delivery build durable demand?','subtitle'),
       P('16-week order dataset | Eight-week launch pilot | 28 September to 22 November 2026 | Data generated 27 December 2026','small'),
       Spacer(1,8)]
cards=Table([[P('CLEAN DELIVERIES','label'),P('NIGHT ORDERS POST LAUNCH','label'),P('NIGHT CM/ORDER','label')],
             [P(f"{audit['clean_delivered_orders']:,}",'value'),P(f'{night.orders:,.0f}','value'),P(f'₹{night.cm_per_order:.2f}','value')]],colWidths=[169,170,169])
cards.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,-1),colors.HexColor('#F6F8FC')),('BOX',(0,0),(-1,-1),.5,colors.HexColor(GRID)),('LEFTPADDING',(0,0),(-1,-1),10),('TOPPADDING',(0,0),(-1,-1),8),('BOTTOMPADDING',(0,0),(-1,-1),8)]))
story += [cards,Spacer(1,15),P('Decision in one sentence','h1'),rich('<b>Keep a restricted night service, end blanket free delivery and improve city-level utilization before expanding.</b> Night volume responds to subsidies, but store fixed costs make the night operation contribution-negative and the treatment-control frequency advantage largely dissipates by week eight.','body')]
story += [img(C/'night_city_margin.png',490),Spacer(1,8),P('Evidence register','h1')]
story += [table([['Economic signal','8-week postlaunch result'],['Night CM after fixed store costs',f'₹{night.cm:,.0f}  /  ₹{night.cm_per_order:.2f} per order'],['Night vs day share',f'{100*night.orders/(night.orders+day.orders):.2f}% of orders; day CM +₹{day.cm_per_order:.2f}/order'],['Free delivery, order frequency',f'+{freq["lift_pct"]:.2f}% ITT lift; p={freq["cluster_normal_p"]:.2g}'],['Free delivery, variable CM',f'₹{var["diff"]:+.2f}/assigned user versus control']],widths=[238,270])]

story += [PageBreak(),P('01   Reconciliation & definitions','h1'),
    P('All output figures come from the delivered-order grain after deduplication, exclusions and refund-linking. “Since launch” starts 2026-09-28 00:00 IST; night is 00:00 through 03:59:59 local.','body')]
qrows=[['Data quality gate','Before / action / after']]
for k,v in qp:qrows.append([k,v])
story += [table(qrows,widths=[350,158]),Spacer(1,12),
    P(f"Reconciliation: {audit['raw_rows']:,} raw - {audit['duplicate_rows_removed']:,} duplicate rows = {audit['after_dedup_rows']:,} unique IDs; - {audit['test_rows_removed_after_dedup']:,} tests - {audit['non_delivered_cancelled_rows']:,} cancellations - {audit['refund_rows_after_cleaning']:,} separate refund transaction rows = {audit['clean_delivered_orders']:,} delivered orders.",'body'),
    P('Timestamp policy: “legacy_pos” ISO strings ending Z are UTC and converted to IST; “app” naive strings are already IST. The 102,224 UTC count refers to raw, pre-deduplication rows. Refund -R IDs were all matched to delivered parent IDs and assigned to the original order time.','body'),
    P('Night capacity cost: 16 enabled stores x 56 nights x ₹2,300 = ₹2,060,800. The full calendar was enumerated even for zero-order nights (zero occurred in these files); allocated cost reconciles exactly.','body')]

story += [PageBreak(),P('02   Unit economics: an honest margin waterfall','h1'),
    P('Net goods revenue = 22% x (gross GMV - order discount - linked refund GMV); add delivery fee. Subtract rider cost by IST placement hour, ₹7/order packaging, and the complete night-store fixed ledger. Net GMV is gross GMV less linked refunds.','body')]
unit_rows=[['Component (post launch)','Night','Day'],
           ['Delivered orders',f'{night.orders:,.0f}',f'{day.orders:,.0f}'],
           ['Gross GMV',f'₹{night.gmv:,.0f}',f'₹{day.gmv:,.0f}'],
           ['Refunds',f'₹{night.refund_gmv:,.0f}',f'₹{day.refund_gmv:,.0f}'],
           ['Discounts',f'₹{night.discount:,.0f}',f'₹{day.discount:,.0f}'],
           ['Delivery fees',f'₹{night.delivery_fee:,.0f}',f'₹{day.delivery_fee:,.0f}'],
           ['Net revenue',f'₹{night.net_revenue:,.0f}',f'₹{day.net_revenue:,.0f}'],
           ['Rider cost',f'₹{night.rider_cost:,.0f}',f'₹{day.rider_cost:,.0f}'],
           ['Packaging',f'₹{night.packaging_cost:,.0f}',f'₹{day.packaging_cost:,.0f}'],
           ['Night store fixed',f'₹{night.night_store_cost:,.0f}',f'₹{day.night_store_cost:,.0f}'],
           ['Contribution margin',f'₹{night.cm:,.0f}',f'₹{day.cm:,.0f}'],
           ['CM/order',f'₹{night.cm_per_order:.2f}',f'₹{day.cm_per_order:.2f}']]
story += [table(unit_rows,[228,140,140]),Spacer(1,8),img(C/'city_hour_band_margin.png',490)]
story += [P(f'Before fixed costs night CM is +₹{variable_unit:.2f}/order; after the full store-night ledger it is −₹{abs(night.cm_per_order):.2f}/order. At observed contribution before fixed cost, ~{break_even:,.0f} night orders would be needed to cover ₹2.06m, +{100*(break_even/night.orders-1):.1f}% vs actual. This is a static illustration, not a forecast.','small')]

story += [PageBreak(),P('03   The randomized free-delivery test','h1'),
    P(f"Sample: {exp['group_sizes']['free_delivery']:,} free-delivery and {exp['group_sizes']['control']:,} control assignments, including every zero-order user. All confidence intervals below are 900-replicate customer-cluster bootstrap intervals; two-sided p-values are cluster-normal approximations. Relative lifts for negative base margins are intentionally suppressed.",'body')]
experiment_rows=[['Outcome','Free delivery','Control','95% CI for difference'],
    ['Night buyer conversion',f'{100*conv["free"]:.2f}%',f'{100*conv["control"]:.2f}%',f'{100*conv["diff_ci95"][0]:+.2f} to {100*conv["diff_ci95"][1]:+.2f} pp'],
    ['Night orders / assigned user',f'{freq["free"]:.4f}',f'{freq["control"]:.4f}',f'{freq["diff_ci95"][0]:+.4f} to {freq["diff_ci95"][1]:+.4f}'],
    ['AOV among night orders',f'₹{aov["free"]:.2f}',f'₹{aov["control"]:.2f}',f'₹{aov["diff_ci95"][0]:+.2f} to {aov["diff_ci95"][1]:+.2f}'],
    ['Variable CM / assigned user',f'₹{var["free"]:.2f}',f'₹{var["control"]:.2f}',f'₹{var["diff_ci95"][0]:+.2f} to {var["diff_ci95"][1]:+.2f}'],
    ['Allocated CM / assigned user',f'₹{cm["free"]:.2f}',f'₹{cm["control"]:.2f}',f'₹{cm["diff_ci95"][0]:+.2f} to {cm["diff_ci95"][1]:+.2f}']]
story += [table(experiment_rows,[170,88,80,170]),Spacer(1,12),img(C/'experiment_novelty.png',480)]
story += [P(f'ITT night-order lift +{freq["lift_pct"]:.2f}% (95% CI {freq["lift_ci95_pct"][0]:+.2f}% to {freq["lift_ci95_pct"][1]:+.2f}%, p={freq["cluster_normal_p"]:.2g}), with essentially no detectable buyer-conversion lift (p={conv["cluster_normal_p"]:.3f}). Week 1-2 vs week 7-8 frequency-gap change −{abs(nov["diff_in_diff_per_assigned_user_last2_vs_first2"]):.4f}/assigned user (p={nov["p_value"]:.2g}).','small')]
story += [P(f'Randomization check: city balance chi-square p={b["city_chi2_p"]:.3f}; prelaunch orders standardized difference {b["pre_orders"]["standardized_difference"]:+.3f}. Signup age standardized difference {b["account_age_days"]["standardized_difference"]:+.3f} (small despite p={b["account_age_days"]["welch_p"]:.4f}). City, prior orders and age adjusted robust Poisson RR {exp["adjusted_frequency_poisson"]["risk_ratio"]:.3f} (95% CI {exp["adjusted_frequency_poisson"]["ci95"][0]:.3f} to {exp["adjusted_frequency_poisson"]["ci95"][1]:.3f}).','small')]

story += [PageBreak(),P('04   Twelve answer-key questions','h1'),
    P('Source of truth: `sql/answers.sql` executed against `data/processed/zippto.sqlite`; full SQL statements follow in the appendix and are also included inline in `reports/answers.md`.','small')]
answer_fmt={
1:f"{audit['clean_delivered_orders']:,} delivered orders",
2:'Bengaluru ₹3,21,23,771.74; Mumbai ₹2,91,64,027.49; Gurugram ₹1,70,17,372.66; Hyderabad ₹1,68,15,852.52',
3:f'{100*night.orders/(night.orders+day.orders):.4f}% ({int(night.orders):,}/{int(night.orders+day.orders):,})',
4:f'Night ₹{night.aov:.2f}; day ₹{day.aov:.2f}',
5:f'Night {night.on_time_pct:.2f}%; day {day.on_time_pct:.2f}%',
6:f'Night ₹{night.cm_per_order:.2f}; day ₹{day.cm_per_order:.2f}',
7:'Hyderabad: −₹54.67/night order',
8:'85.72% (7,687 of 8,968 night customers)',
9:f'Night {night.refund_rate_pct:.2f}%; day {day.refund_rate_pct:.2f}%',
10:f'{audit["duplicate_rows_removed"]:,}',
11:f'{audit["raw_utc_rows"]:,}',
12:f'Free {freq["free"]:.6f}; control {freq["control"]:.6f}; +{freq["lift_pct"]:.2f}%'
}
rows=[['#','Business question','Checked answer / SQL']]
for z in answers:
    i=z['question']; rows.append([str(i),z['label'],answer_fmt[i]+'\nSQL: Q'+str(i)+' in exact query appendix'])
story += [table(rows,[25,195,288]),Spacer(1,12),P('Scope and definitions','h2'),P('All 12 answers use cleaned delivered orders and original IST order placement time; refunds are separate transactions joined by parent ID. Q1 covers all 16 weeks. Q10 and Q11 use the pre-cleaning raw-data audit. All other answers use the 8 weeks since launch; experiment denominators include all 42,000 assigned users.','small')]

story += [PageBreak(),P('05   Recommendation, uncertainty and AI judgment','h1'),P('Recommended operating decision','h2')]
story += [P('Keep night operation on a limited basis, end blanket waivers, shrink wasted capacity in Hyderabad/Gurugram and test thresholds or narrower night fees. Require non-negative city-night CM/order after the full store calendar, a non-inferior on-time rate, and no day-order harm before adding stores.','body')]
story += [P('Bonus checks','h2'),P('Night buyers had 3.454 prelaunch daytime orders/person and 3.439 postlaunch; non-night buyers rose from 3.399 to 3.437. This selection-based cohort contrast does not establish a causal effect of night usage on daytime demand.','body'),
    P(f'Conservative flat four-week night demand forecast: {forecast.groupby("city_clean").predicted_night_orders.sum().sum():,.0f} orders across four cities (last-four-week average by city). Uncertainty bands are descriptive heuristics only, not calibrated probabilities.','body')]
story += [P(f'Randomized daytime spillover check: treatment {exp["metrics"]["day_orders_per_assigned_user"]["free"]:.3f} vs control {exp["metrics"]["day_orders_per_assigned_user"]["control"]:.3f} day orders per assigned user (p={exp["metrics"]["day_orders_per_assigned_user"]["cluster_normal_p"]:.3f}); no detectable spillover in this time window.','body')]
story += [P('Why the experiment could still mislead','h2'),P('Randomization assigns a fee policy, not whether someone buys at night; comparing “night buyers only” can cause selection bias. Fixed store costs are shared across assigned users and stores; the causal waiver profit test focuses on variable CM per assigned user. Store interference, fee compliance, city heterogeneity, repeat-day cannibalization, limited eight-week follow-up and multiple diagnostics warrant caution.','body')]
story += [P('Where AI helped, how results were verified, one real error','h2'),P('AI assisted in drafting the cleaning rules, SQLite queries, experiment bootstrap and dashboard code. Validation uses explicit invariants: every refund has a parent, duplicate IDs agree on financial fields, the all-store-night cost ledger reconciles to ₹2,060,800, and the 12 results are independently executed as SQL.','body')]
story += [P('One AI-generated mistake was discovered and repaired: the original bootstrap helper tried computing percentage uplift for negative contribution-margin baselines, producing an empty-array percentile error. It was corrected to report rupee differences and intervals, not misleading percentage lifts, when the baseline is negative.','body')]
story += [P('Artifacts for independent review','h2'),P('Repository includes raw data, Python cleaning pipeline, SQLite build, the exact 12 SQL queries, audit JSON, reproducible statistical analysis, Streamlit app, and static report/memo. The dashboard has interactive city, week, hour-band and experiment filters, store/order drill-down and a verified-question matcher.','body')]

story += [PageBreak(),P('Appendix   Exact executed SQL for all 12 answers','h1'),P('These statements are copied from the SQLite answer runner. One database can be regenerated from the supplied raw files using `python src/analyze.py`.','small')]
for z in answers:
    i=z['question'];q=z['query']
    story.append(P(f'Q{i}. {z["label"]}','h2'))
    wrapped=[]
    for line in q.splitlines():
        if len(line)<=98:wrapped.append(line)
        else:wrapped.extend(textwrap.wrap(line,98,break_long_words=False,replace_whitespace=False,subsequent_indent='    '))
    story.append(Preformatted('\n'.join(wrapped),styles['code'],maxLineLength=98))
    story.append(Spacer(1,9))
doc(R/'analysis_report.pdf',story)
print('Reports written:',R/'analysis_report.pdf',R/'CFO_memo.pdf')
