# Draws docs/images/sql_schema.png (the p01 SQL schema diagram). Run from the project root.
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
NAVY="#0B2545"; TEAL="#1F6F8B"; GREY="#6B7280"; LIGHT="#F3F4F6"; AMBER="#B45309"
fig,ax=plt.subplots(figsize=(16,10),dpi=150); ax.set_xlim(0,160); ax.set_ylim(0,100); ax.axis("off")
def box(x,y,w,title,rows,color,sub=""):
    h=4.2+2.35*len(rows)
    ax.add_patch(FancyBboxPatch((x,y-h),w,h,boxstyle="round,pad=0.3,rounding_size=1.2",fc="white",ec=color,lw=1.8))
    ax.add_patch(FancyBboxPatch((x,y-4.2),w,4.2,boxstyle="round,pad=0.3,rounding_size=1.2",fc=color,ec=color,lw=1.8))
    ax.text(x+1.2,y-2.1,title,color="white",fontsize=11,fontweight="bold",va="center")
    if sub: ax.text(x+w-1,y-2.1,sub,color="white",fontsize=8,va="center",ha="right")
    for i,r in enumerate(rows):
        bold = r.startswith("PK ") or r.startswith("FK ")
        ax.text(x+1.2,y-5.6-2.35*i,r,fontsize=8.3,color=NAVY if bold else "#111827",fontweight="bold" if bold else "normal",va="center")
    return (x,y,w,h)
ax.text(80,98,"PortfolioDB, schema p01: from raw table to star schema",ha="center",fontsize=16,fontweight="bold",color=NAVY)
ax.text(80,95.2,"raw (all text) -> stg_loans (typed, cleaned, flagged, banded) -> star schema views -> Power BI.  model_scores is written by python/credit_scoring.py",ha="center",fontsize=9.5,color=GREY)
r=box(2,90,36,"raw credit_risk_data",["32,581 rows, 29 columns, all text","client_ID, person_age, person_income","person_home_ownership, person_emp_length","loan_intent, loan_grade, loan_amnt","loan_int_rate, loan_status","loan_percent_income","cb_person_default_on_file","cb_person_cred_hist_length","gender, marital_status, education_level","country, state, city, lat, long","employment_type, loan_term_months","loan_to_income_ratio, other_debt","debt_to_income_ratio, open_accounts","credit_utilization_ratio","past_delinquencies","_source_file, _loaded_at"],GREY,"TABLE")
s=box(2,42,30,"stg_loans",["typed with TRY_CAST, trimmed","labels in title case, BC renamed","age / emp length rules (R1, R2)","7 flag_* columns + dq_flag","age, income, amount, rate,","LTI, DTI, credit history bands","+ *_sort columns for ordering"],AMBER,"32,581 rows, VIEW")
ax.annotate("",xy=(17,42.3),xytext=(17,r[1]-r[3]-0.4),arrowprops=dict(arrowstyle="-|>",color=GREY,lw=1.6))
f=box(62,62,38,"fact_loan",["FK borrower_key","FK geography_key","FK loan_product_key","loan_id (degenerate, = client_id)","loan_amount, loan_int_rate, person_income","loan_to_income_ratio, debt_to_income_ratio","other_debt, credit_utilization_ratio","open_accounts, past_delinquencies","is_default, defaulted_amount","loan_amount_band, int_rate_band","lti_band, dti_band","flag_* columns, dq_flag_count, dq_flag"],NAVY,"32,581 rows")
b=box(62,92,38,"dim_borrower",["PK borrower_key","client_id, person_age, age_band","gender, marital_status, education_level","home_ownership, employment_type","emp_length_years, income_band","prior_default_on_file","credit_history_years, credit_history_band"],TEAL,"32,581 rows")
g=box(122,60,32,"dim_geography",["PK geography_key","country (USA, UK, Canada)","state (9), city (18)","city_latitude, city_longitude"],TEAL,"18 rows")
p=box(62,24,38,"dim_loan_product",["PK loan_product_key","loan_intent (6)","loan_grade (A to G), loan_grade_sort","grade_tier","loan_term_months, loan_term_label"],TEAL,"166 rows")
m=box(122,92,32,"model_scores",["PK client_id  (= fact_loan.loan_id)","pd_score (0 to 1)","risk_decile (1 to 10)","model_set (train / test)","32,581 rows, from Python"],"#7C3AED","TABLE")
for (x1,y1),(x2,y2) in [((32.5,30),(62,55)),((32.5,34),(62,72)),((32.5,26),(62,18))]:
    ax.annotate("",xy=(x2,y2),xytext=(x1,y1),arrowprops=dict(arrowstyle="-|>",color=AMBER,lw=1.1,alpha=0.55,connectionstyle="arc3,rad=0.05"))
def rel(xy1,xy2,l1,l2):
    ax.plot([xy1[0],xy2[0]],[xy1[1],xy2[1]],color=NAVY,lw=2)
    ax.text(xy1[0],xy1[1],l1,fontsize=9,fontweight="bold",color=NAVY,ha="center",va="center",bbox=dict(fc="white",ec=NAVY,boxstyle="circle,pad=0.15"))
    ax.text(xy2[0],xy2[1],l2,fontsize=9,fontweight="bold",color=NAVY,ha="center",va="center",bbox=dict(fc="white",ec=NAVY,boxstyle="circle,pad=0.15"))
rel((81,92-b[3]-0.8),(81,62.8),"1","*")
rel((122,56),(100.8,56),"1","*")
rel((81,24.8),(81,62-f[3]-0.8),"1","*")
rel((122,86),(100.8,60),"1","1")
ax.text(17,10,"stg_loans feeds all three\ndimensions and the fact",fontsize=8.5,color=AMBER,ha="center")
ax.text(80,1.5,"Relationships in Power BI: one-to-many, single direction, from each dimension to fact_loan; model_scores joins one-to-one on loan_id.  No date table: the source has no dates.",ha="center",fontsize=9,color=GREY)
plt.savefig("docs/images/sql_schema.png",bbox_inches="tight",facecolor="white"); print("ok")
