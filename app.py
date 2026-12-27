"""Zippto Night Owl | interactive Streamlit dashboard.

Deploy on Streamlit Community Cloud pointing to this file. All filters and KPIs are
computed from the exact same cleaned, reconciled order-level export as the report.
"""
import json
from pathlib import Path
import sqlite3
import pandas as pd
import numpy as np
import plotly.express as px
import streamlit as st

ROOT=Path(__file__).resolve().parent
DATA=ROOT/'data'/'processed'

st.set_page_config(page_title='Zippto | Night Owl',page_icon='🌙',layout='wide')
st.markdown('''<style>
.block-container {padding-top: 1.5rem;}
h1,h2,h3 {letter-spacing:-.025em}
div[data-testid="stMetric"] {padding:14px 16px;border:1px solid #e2e8f0;border-radius:12px;background:#fafbff;}
</style>''',unsafe_allow_html=True)

@st.cache_data(show_spinner=False)
def load():
    df=pd.read_csv(DATA/'clean_orders.csv.gz',parse_dates=['created_ist'])
    users=pd.read_csv(DATA/'experiment_users.csv.gz')
    weekly=pd.read_csv(DATA/'experiment_weekly.csv')
    forecast=pd.read_csv(DATA/'night_forecast.csv')
    answers=json.loads((DATA/'answers.json').read_text())
    audit=json.loads((DATA/'quality_audit.json').read_text())
    experiment=json.loads((DATA/'experiment_results.json').read_text())
    return df,users,weekly,forecast,answers,audit,experiment

try:
    orders,users,weekly,forecast,answers,audit,experiment=load()
except FileNotFoundError as exc:
    st.error(f'Missing processed data: {exc}. Run `python src/analyze.py` then `python src/build_answers.py`.')
    st.stop()

st.title('🌙 Zippto Night Owl')
st.caption('16 weeks · four cities · IST · delivered orders · launch 28 Sep 2026 · report and dashboard share the same calculations')

with st.sidebar:
    st.header('Explore')
    city=st.multiselect('Cities',sorted(orders.city_clean.unique()),default=sorted(orders.city_clean.unique()))
    bands_order=['00-04 night','04-06 shoulder','06-22 day','22-24 shoulder']
    band=st.multiselect('Hour bands',bands_order,default=bands_order)
    weeks=st.multiselect('Weeks (1-8 prelaunch, 9-16 postlaunch)',list(range(1,17)),default=list(range(9,17)))
    treatment=st.multiselect('Experiment groups',['free_delivery','control'],default=['free_delivery','control'])
    st.divider()
    st.caption('Hour band is based on placement time in IST. Monetary values in INR. Night repeat rate recalculates within the filtered order scope.')
    st.caption('Free vs control experiment comparisons always require both groups and use assigned-user denominators.')

frame=orders.loc[orders.city_clean.isin(city) & orders.hour_band.isin(band) & orders.week_index.isin(weeks) & orders.experiment_group.isin(treatment)].copy()

if frame.empty:
    st.warning('No delivered orders match these filters. Expand the selection to see results.')
    st.stop()

n=len(frame)
night=frame[frame.is_night.eq(1)]
repeat_counts=night.groupby('customer_id').size()
repeat=float(100*(repeat_counts.ge(2)).mean()) if len(repeat_counts) else float('nan')
def money(x):return f'₹{x:,.2f}'

metric_cols=st.columns(6)
items=[
    ('Orders',f'{n:,}'),
    ('Net GMV',money(frame.net_gmv.sum())),
    ('AOV (gross GMV)',money(frame.gmv.mean())),
    ('CM / order',money(frame.contribution_margin.mean())),
    ('Night repeat rate',f'{repeat:.1f}%' if not np.isnan(repeat) else 'N/A'),
    ('On time',f'{100*frame.on_time.mean():.1f}%')
]
for col,(name,value) in zip(metric_cols,items):
    with col:st.metric(name,value)

tab1,tab2,tab3,tab4,tab5=st.tabs(['📈 Performance','💰 Unit economics','🧪 Experiment','🔎 Drill-down','💬 Ask the data'])

with tab1:
    st.subheader('Order volume and net GMV by week')
    x=frame.groupby(['week_index','hour_band'],as_index=False).agg(orders=('order_id','size'),net_gmv=('net_gmv','sum'))
    c1,c2=st.columns(2)
    with c1:st.plotly_chart(px.bar(x,x='week_index',y='orders',color='hour_band',barmode='stack',labels={'week_index':'Dataset week','orders':'Orders'},title='Delivered orders'),use_container_width=True)
    with c2:st.plotly_chart(px.bar(x,x='week_index',y='net_gmv',color='hour_band',barmode='stack',labels={'week_index':'Dataset week','net_gmv':'Net GMV (₹)'},title='Net GMV'),use_container_width=True)
    city_perf=frame.groupby('city_clean',as_index=False).agg(orders=('order_id','size'),net_gmv=('net_gmv','sum'),margin=('contribution_margin','sum'),on_time=('on_time','mean'))
    c3,c4=st.columns(2)
    with c3:st.plotly_chart(px.bar(city_perf,x='city_clean',y='orders',title='Orders by city',labels={'city_clean':'City'}),use_container_width=True)
    with c4:st.plotly_chart(px.bar(city_perf,x='city_clean',y='margin',title='Contribution margin by city (₹)',labels={'city_clean':'City','margin':'Margin (₹)'}),use_container_width=True)

with tab2:
    st.subheader('GMV → net revenue → contribution margin')
    econ=frame.groupby(['city_clean','hour_band'],as_index=False).agg(orders=('order_id','size'),gmv=('gmv','sum'),refunds=('refund_gmv','sum'),discounts=('discount','sum'),delivery_fees=('delivery_fee','sum'),net_revenue=('net_revenue','sum'),rider=('rider_cost','sum'),packaging=('packaging_cost','sum'),store=('night_store_cost','sum'),cm=('contribution_margin','sum'))
    econ['cm_per_order']=econ.cm/econ.orders
    st.plotly_chart(px.bar(econ,x='city_clean',y='cm_per_order',color='hour_band',barmode='group',title='Margin per delivered order by city and hour band',labels={'cm_per_order':'₹ / order','city_clean':'City'}),use_container_width=True)
    cost_breakdown=pd.DataFrame([
        ('Goods margin after discounts and refunds',float((frame.net_revenue-frame.delivery_fee).sum())),
        ('Delivery fees collected',float(frame.delivery_fee.sum())),
        ('Rider costs',-float(frame.rider_cost.sum())),
        ('Packaging costs',-float(frame.packaging_cost.sum())),
        ('All enabled night-store fixed costs allocated',-float(frame.night_store_cost.sum()))
    ],columns=['component','inr'])
    st.plotly_chart(px.bar(cost_breakdown,x='component',y='inr',title='Margin component totals (negative bars are costs)',labels={'component':'Component','inr':'INR'}),use_container_width=True)
    st.dataframe(econ.sort_values(['city_clean','hour_band']),hide_index=True,use_container_width=True)
    st.info('Night fixed overhead is ₹2,300 per enabled store *per night*. Every enabled store-night is costed, including nights with zero orders. Filters select a subset of allocated order costs; only the full postlaunch night scope equals total fixed spend.')

with tab3:
    st.subheader('Randomized free delivery vs control · intent to treat')
    st.caption('Use the entire experiment assignment denominator, including customers with zero night orders. For causal comparability, this tab uses all night hour-bands and all 8 postlaunch weeks, but respects selected cities.')
    u=users[users.city.isin(city)]
    dn=orders[(orders.city_clean.isin(city)) & (orders.week_index.between(9,16)) & orders.is_night.eq(1)]
    agg=dn.groupby(['customer_id','experiment_group']).agg(orders=('order_id','size'),gmv=('gmv','sum'),cm=('contribution_margin','sum'),variable_cm=('variable_cm','sum')).reset_index()
    ec=u[['customer_id','experiment_group']].merge(agg[['customer_id','orders','gmv','cm','variable_cm']],on='customer_id',how='left').fillna(0)
    a=ec.groupby('experiment_group').agg(assigned_users=('customer_id','size'),night_orders=('orders','sum'),gross_gmv=('gmv','sum'),cm=('cm','sum'),variable_cm=('variable_cm','sum'),buyers=('orders',lambda z:z.gt(0).sum()))
    a['orders_per_user']=a.night_orders/a.assigned_users
    a['conversion_pct']=100*a.buyers/a.assigned_users
    a['aov']=a.gross_gmv/a.night_orders
    a['cm_per_user']=a.cm/a.assigned_users
    a['variable_cm_per_user']=a.variable_cm/a.assigned_users
    st.dataframe(a.round(3),use_container_width=True)
    if len(a)==2 and a.loc['control','orders_per_user']>0:
        lift=100*(a.loc['free_delivery','orders_per_user']/a.loc['control','orders_per_user']-1)
        st.metric('Night orders / assigned user lift',f'{lift:.2f}%')
    if len(city)==4:
        v=experiment['metrics']
        st.write(f"**Full-sample ITT:** night orders +{v['night_orders_per_assigned_user']['lift_pct']:.2f}% "
                 f"(95% bootstrap CI {v['night_orders_per_assigned_user']['lift_ci95_pct'][0]:.2f}% to {v['night_orders_per_assigned_user']['lift_ci95_pct'][1]:.2f}%, "
                 f"cluster-normal p={v['night_orders_per_assigned_user']['cluster_normal_p']:.2g}). "
                 f"Conversion p={v['conversion']['cluster_normal_p']:.3f}. "
                 'These intervals are full-sample results, not re-estimated for selected cities.')
    trend=weekly.loc[weekly.launch_week.between(1,8)]
    if len(city)<4:
        tmp=dn.copy();tmp['launch_week']=tmp.week_index-8
        trend=tmp.groupby(['launch_week','experiment_group'],as_index=False).agg(orders=('order_id','size'))
        den=u.experiment_group.value_counts()
        trend['orders_per_user']=trend.orders/trend.experiment_group.map(den)
    st.plotly_chart(px.line(trend,x='launch_week',y='orders_per_user',color='experiment_group',markers=True,title='Novelty test: weekly night orders per assigned user',labels={'launch_week':'Weeks after launch','orders_per_user':'Orders / assigned user'}),use_container_width=True)
    st.caption('Experiment margin includes common store overhead allocated to orders. Variable contribution margin per assigned user is the cleaner causal comparison because fixed store costs do not change with the assignment.')

with tab4:
    st.subheader('From city to store to order')
    options=['All stores']+sorted(frame.store_id.unique().tolist())
    store=st.selectbox('Choose store',options)
    d=frame if store=='All stores' else frame[frame.store_id.eq(store)]
    store_summary=d.groupby(['city_clean','store_id'],as_index=False).agg(orders=('order_id','size'),gmv=('gmv','sum'),net_gmv=('net_gmv','sum'),margin=('contribution_margin','sum'),on_time=('on_time','mean'))
    store_summary['cm_per_order']=store_summary.margin/store_summary.orders
    st.dataframe(store_summary.sort_values('margin'),use_container_width=True,hide_index=True)
    st.caption(f'{len(d):,} matching order rows. The table below supports sorting, filtering, and CSV download.')
    cols=['order_id','created_ist','city_clean','store_id','customer_id','experiment_group','hour_band','gmv','discount','refund_gmv','net_gmv','net_revenue','rider_cost','packaging_cost','night_store_cost','contribution_margin','on_time']
    detail=d[cols].sort_values('created_ist',ascending=False)
    st.dataframe(detail,use_container_width=True,hide_index=True,height=360)
    st.download_button('Download filtered order detail (.csv)',detail.to_csv(index=False).encode('utf-8'),'zippto_filtered_orders.csv','text/csv')

with tab5:
    st.subheader('Ask the data - verified SQL question matcher')
    st.caption('A deterministic, auditable matcher for the twelve required questions; not a generative AI system and does not execute arbitrary user SQL. Answers use the full cleaned dataset, not sidebar filters.')
    for idx,item in enumerate(answers):
        if st.button(f"Q{item['question']}: {item['label']}",key=f'q{idx}'):
            st.session_state['asked_idx']=idx
    ask=st.chat_input('E.g., What is the night repeat rate?')
    if ask:
        words=set(__import__('re').findall(r'[a-z]+',ask.lower()))-{'the','is','of','by','how','many','what','and','after','since','a','an','in','for','are','on','to'}
        scores=[]
        for j,item in enumerate(answers):
            qwords=set(__import__('re').findall(r'[a-z]+',item['label'].lower()))
            scores.append((len(words & qwords),j))
        if max(scores)[0]>=1: st.session_state['asked_idx']=max(scores)[1]
        else:st.warning('Please choose one of the twelve verified business questions above.')
    if 'asked_idx' in st.session_state:
        choice=answers[st.session_state['asked_idx']]
        st.markdown(f"**Q{choice['question']}: {choice['label']}**")
        st.dataframe(pd.DataFrame(choice['result']),hide_index=True,use_container_width=True)
        st.code(choice['query'],language='sql')
    st.divider()
    st.subheader('Four-week night demand projection (bonus)')
    fc=forecast[forecast.city_clean.isin(city)]
    st.dataframe(fc,hide_index=True,use_container_width=True)
    st.caption('Four-week trailing-average forecast with heuristic error bands; only 8 weeks of post-launch history, not a calibrated prediction interval.')

with st.expander('Data-quality and cost reconciliation'):
    st.json(audit)
    st.caption('Original source, queries and generated reports live in this repository. The raw SQLite database is optional for the dashboard but is included for SQL verification.')
