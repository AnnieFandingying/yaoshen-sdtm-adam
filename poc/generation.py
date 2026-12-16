"""Fail-closed SAS skeleton generator for a narrow, user-mapped PoC."""

from __future__ import annotations

import re
from typing import Any


TASKS = {
    "baseline": "基线描述性复核",
    "teae": "TEAE 人数汇总候选",
    "continuous": "连续型终点 ANCOVA 候选",
    "binary": "二分类终点率比较候选",
    "km": "单终点 Kaplan-Meier 候选",
}


def _sas_name(value: str) -> str:
    value = str(value or "")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,31}", value):
        raise ValueError("SAS 数据集和变量名必须是最多 32 位的常规 SAS 名称")
    return value


def _sas_dataset(value: str) -> str:
    parts = str(value or "").split(".")
    if len(parts) == 1:
        return _sas_name(parts[0])
    if len(parts) == 2:
        return ".".join(_sas_name(part) for part in parts)
    raise ValueError("SAS 数据集只能是 member 或 libref.member")


def _sas_value(value: str) -> str:
    value = str(value or "")
    if not re.fullmatch(r"[A-Za-z0-9 _-]{1,32}", value):
        raise ValueError("Analysis flag value must be a short alphanumeric SAS character value")
    return value


def _header(task: str, dataset: str, fields: dict[str, str]) -> str:
    pairs = ", ".join(f"{key}={value}" for key, value in fields.items())
    return f"""/*
 * STAT REVIEW PoC | {TASKS[task]}
 * STATUS: CANDIDATE - NOT VALIDATED; confirm mappings and SAP before execution.
 * Source: ADaM dataset {dataset}; mapped fields: {pairs}
 * Analysis-population flag must be a confirmed character variable/value.
 * No external macros. No patient-level output is uploaded by this prototype.
 */
options validvarname=v7 mprint mlogic symbolgen;
%let adam_path = /CHANGE/TO/APPROVED/ADAM/PATH;
libname adam "&adam_path";
%let source_ds = {dataset};

"""


def generate_sas(task: str, dataset: str, mapping: dict[str, str], rule_confirmed: bool = False) -> str:
    if task not in TASKS:
        raise ValueError("未知任务类型")
    dataset = _sas_dataset(dataset)
    if not rule_confirmed:
        raise ValueError("尚未确认统计规则；请在界面逐条确认适用规则后再生成")
    required = {
        "baseline": ["population_flag", "treatment", "subject", "age", "sex"],
        "teae": ["population_flag", "treatment", "subject", "treatment_emergent", "soc", "pt"],
        "continuous": ["population_flag", "treatment", "subject", "change", "baseline"],
        "binary": ["population_flag", "treatment", "subject", "response"],
        "km": ["population_flag", "treatment", "subject", "time", "event"],
    }[task]
    fields = {key: _sas_name(mapping.get(key, "")) for key in required}
    fields["population_value"] = _sas_value(mapping.get("population_value", "Y"))
    lib_dataset = dataset if "." in dataset else "adam." + dataset
    preamble = _header(task, lib_dataset, fields)
    exists = f"%if not %sysfunc(exist({lib_dataset})) %then %do;\n  %put ERROR: Required ADaM dataset {lib_dataset} not found.;\n  %abort cancel;\n%end;\n"
    if task == "baseline":
        body = f"""data work._baseline;
  set {lib_dataset};
  if upcase(strip({fields['population_flag']})) ne upcase('{fields['population_value']}') then delete;
  if missing({fields['treatment']}) or missing({fields['subject']}) then delete;
run;
proc sql noprint;
  create table work._duplicate_subjects as
    select {fields['subject']}, count(*) as _n
    from work._baseline group by {fields['subject']} having count(*) > 1;
  select count(*) into :_duplicate_subjects trimmed from work._duplicate_subjects;
quit;
%if &_duplicate_subjects > 0 %then %do;
  %put ERROR: ADSL must have one baseline row per subject; investigate duplicates.;
  %abort cancel;
%end;
proc means data=work._baseline n mean std median q1 q3 min max;
  class {fields['treatment']}; var {fields['age']};
  title "Baseline age summary - verify population and SAP rules";
run;
proc freq data=work._baseline;
  tables {fields['treatment']}*{fields['sex']} / missing;
  title "Baseline sex frequency - verify denominator and categories";
run;
title;
"""
    elif task == "teae":
        body = f"""data work._teae;
  set {lib_dataset};
  if upcase(strip({fields['population_flag']})) ne upcase('{fields['population_value']}') then delete;
  if upcase(strip({fields['treatment_emergent']})) ne 'Y' then delete;
  if missing({fields['treatment']}) or missing({fields['subject']}) then delete;
run;
proc sort data=work._teae nodupkey;
  by {fields['treatment']} {fields['subject']} {fields['soc']} {fields['pt']};
run;
proc freq data=work._teae;
  tables {fields['treatment']}*{fields['soc']}*{fields['pt']} / list missing;
  title "TEAE event rows after subject/SOC/PT deduplication - not a validated incidence table";
run;
title;
/* This table does not calculate SAP-specific percentages or safety denominators. */
"""
    elif task == "continuous":
        body = f"""data work._efficacy;
  set {lib_dataset};
  if upcase(strip({fields['population_flag']})) ne upcase('{fields['population_value']}') then delete;
  if missing({fields['treatment']}) or missing({fields['subject']}) then delete;
run;
proc sql noprint;
  create table work._duplicate_subjects as
    select {fields['subject']}, count(*) as _n
    from work._efficacy group by {fields['subject']} having count(*) > 1;
  select count(*) into :_duplicate_subjects trimmed from work._duplicate_subjects;
quit;
%if &_duplicate_subjects > 0 %then %do;
  %put ERROR: Filter source to SAP-specified endpoint/visit and one row per subject.;
  %abort cancel;
%end;
proc glm data=work._efficacy;
  class {fields['treatment']};
  model {fields['change']} = {fields['baseline']} {fields['treatment']} / solution;
  lsmeans {fields['treatment']} / pdiff cl;
  title "Continuous endpoint ANCOVA candidate - verify analysis visit and model";
run;
quit;
title;
/* Confirm estimand, analysis set, visit window, covariates and missing-data method. */
"""
    elif task == "binary":
        body = f"""data work._binary;
  set {lib_dataset};
  if upcase(strip({fields['population_flag']})) ne upcase('{fields['population_value']}') then delete;
  if missing({fields['treatment']}) or missing({fields['response']}) then delete;
run;
proc sql noprint;
  create table work._duplicate_subjects as
    select {fields['subject']}, count(*) as _n
    from work._binary group by {fields['subject']} having count(*) > 1;
  select count(*) into :_duplicate_subjects trimmed from work._duplicate_subjects;
quit;
%if &_duplicate_subjects > 0 %then %do;
  %put ERROR: Filter source to SAP-specified endpoint/visit and one row per subject.;
  %abort cancel;
%end;
proc freq data=work._binary;
  tables {fields['treatment']}*{fields['response']} / riskdiff cl;
  title "Binary endpoint risk difference candidate - verify response definition and CI";
run;
title;
/* Confirm analysis population, response cut-off, stratification and SAP CI method. */
"""
    else:
        body = f"""data work._survival;
  set {lib_dataset};
  if upcase(strip({fields['population_flag']})) ne upcase('{fields['population_value']}') then delete;
  if missing({fields['treatment']}) or missing({fields['time']}) then delete;
  if {fields['event']} not in (0, 1) then do;
    put "ERROR: Event indicator must be coded 0/1; review source mapping.";
    abort cancel;
  end;
run;
proc sql noprint;
  create table work._duplicate_subjects as
    select {fields['subject']}, count(*) as _n
    from work._survival group by {fields['subject']} having count(*) > 1;
  select count(*) into :_duplicate_subjects trimmed from work._duplicate_subjects;
quit;
%if &_duplicate_subjects > 0 %then %do;
  %put ERROR: Filter ADTTE to SAP-specified endpoint and one row per subject.;
  %abort cancel;
%end;
ods output ProductLimitEstimates=work._km_estimates Quartiles=work._km_quartiles;
proc lifetest data=work._survival plots=survival(atrisk);
  time {fields['time']}*{fields['event']}(0);
  strata {fields['treatment']};
  title "Single TTE KM candidate - verify event, censoring and time units";
run;
title;
/* Source-to-ADTTE derivation, risk-set schedule and specified time points are not inferred. */
"""
    return preamble + exists + body


def generate_orr_sas(
    dataset: str,
    mapping: dict[str, str],
    response_value: str,
    rule_confirmed: bool = False,
) -> str:
    """Generate the narrow ORR proportion candidate when SAP defines its coding and CI."""
    if not rule_confirmed:
        raise ValueError("尚未确认 ORR 统计规则；请先核对分析集、应答编码和置信区间")
    dataset = _sas_dataset(dataset)
    fields = {
        key: _sas_name(mapping.get(key, ""))
        for key in ["population_flag", "treatment", "subject", "response"]
    }
    fields["population_value"] = _sas_value(mapping.get("population_value", "Y"))
    if not re.fullmatch(r"\d{1,3}", str(response_value or "")):
        raise ValueError("ORR 应答值必须是 SAP 明确规定的整数编码")
    lib_dataset = dataset if "." in dataset else "adam." + dataset
    return f'''/*
 * STAT REVIEW PoC | ORR proportion with exact binomial confidence interval
 * STATUS: CANDIDATE - NOT VALIDATED; confirm mappings and SAP before execution.
 * Source: ADaM dataset {lib_dataset}; response value {fields['response']}={response_value}
 * SAP specifies that non-response and missing/NE response are retained as 0.
 * No external macros. No patient-level output is uploaded by this prototype.
 */
options validvarname=v7 mprint mlogic symbolgen;
%let adam_path = /CHANGE/TO/APPROVED/ADAM/PATH;
libname adam "&adam_path";

data work._orr;
  set {lib_dataset};
  if upcase(strip({fields['population_flag']})) ne upcase('{fields['population_value']}') then delete;
  if missing({fields['subject']}) or missing({fields['treatment']}) then delete;
  /* SAP-defined binary coding keeps NE/missing outcomes in the denominator as non-response. */
  _RESPONDER = ({fields['response']} = {response_value});
run;

proc sql noprint;
  create table work._orr_duplicate_subjects as
    select {fields['subject']}, count(*) as _n
    from work._orr
    group by {fields['subject']}
    having calculated _n > 1;
  select count(*) into :_orr_duplicate_subjects trimmed
    from work._orr_duplicate_subjects;
quit;
%if &_orr_duplicate_subjects > 0 %then %do;
  %put ERROR: ORR input must contain one record per subject; review SAP endpoint/visit selection.;
  %abort cancel;
%end;

proc sort data=work._orr;
  by {fields['treatment']};
run;
proc freq data=work._orr;
  by {fields['treatment']};
  tables _RESPONDER / binomial(level='1') alpha=0.05;
  exact binomial;
  title "ORR with SAP-defined exact binomial confidence interval";
run;
title;
'''


def generate_teae_incidence_sas(
    safety_dataset: str,
    event_dataset: str,
    mapping: dict[str, str],
    rule_confirmed: bool = False,
) -> str:
    """Generate a TEAE incidence candidate with a separate safety denominator."""
    if not rule_confirmed:
        raise ValueError("尚未确认 TEAE 统计口径")
    safety_dataset = _sas_dataset(safety_dataset)
    event_dataset = _sas_dataset(event_dataset)
    fields = {
        key: _sas_name(mapping.get(key, ""))
        for key in ["population_flag", "treatment", "subject", "treatment_emergent", "soc", "pt"]
    }
    population_value = _sas_value(mapping.get("population_value", "Y"))
    teae_value = _sas_value(mapping.get("treatment_emergent_value", "Y"))
    safety_ref = safety_dataset if "." in safety_dataset else "adam." + safety_dataset
    event_ref = event_dataset if "." in event_dataset else "adam." + event_dataset
    return f'''/*
 * TEAE incidence candidate. Review the SAP flags, treatment variable and table shell.
 * The denominator is counted from the safety population source, independently of AE records.
 * Output distinguishes subjects with >=1 event (n), event records (e), population N and percent.
 * Status: candidate only. Not executed or validated in this prototype.
 */
options validvarname=v7;
%let adam_path = /CHANGE/TO/APPROVED/ADAM/PATH;
libname adam "&adam_path";
%if not %sysfunc(exist({safety_ref})) %then %do;
  %put ERROR: Safety population dataset {safety_ref} not found.;
  %abort cancel;
%end;
%if not %sysfunc(exist({event_ref})) %then %do;
  %put ERROR: AE dataset {event_ref} not found.;
  %abort cancel;
%end;

data work._safety_population;
  set {safety_ref};
  if upcase(strip({fields['population_flag']})) = upcase('{population_value}');
  if missing({fields['subject']}) or missing({fields['treatment']}) then delete;
  keep {fields['subject']} {fields['treatment']};
run;

proc sql noprint;
  create table work._duplicate_safety_subjects as
    select {fields['subject']}, count(*) as _n
    from work._safety_population
    group by {fields['subject']}
    having calculated _n > 1;
  select count(*) into :_duplicate_safety_subjects trimmed
    from work._duplicate_safety_subjects;
quit;
%if &_duplicate_safety_subjects > 0 %then %do;
  %put ERROR: Safety population must have one row per subject before denominator calculation.;
  %abort cancel;
%end;

data work._teae_events;
  set {event_ref};
  if upcase(strip({fields['treatment_emergent']})) ne upcase('{teae_value}') then delete;
  if missing({fields['subject']}) then delete;
  keep {fields['subject']} {fields['soc']} {fields['pt']};
run;

proc sql;
  create table work._teae_subject_level as
    select distinct p.{fields['treatment']}, p.{fields['subject']}, e.{fields['soc']}, e.{fields['pt']}
    from work._safety_population as p
    inner join work._teae_events as e
      on p.{fields['subject']} = e.{fields['subject']};

  create table work._teae_denominator as
    select {fields['treatment']}, count(distinct {fields['subject']}) as N
    from work._safety_population
    group by {fields['treatment']};

  create table work._teae_overall as
    select d.{fields['treatment']}, 'OVERALL' as SOC length=64, 'Any TEAE' as PT length=128,
           count(distinct s.{fields['subject']}) as n,
           (select count(*) from work._teae_events as e
             inner join work._safety_population as p
               on e.{fields['subject']} = p.{fields['subject']}
             where p.{fields['treatment']} = d.{fields['treatment']}) as e,
           d.N,
           case when d.N > 0 then calculated n / d.N * 100 else . end as percent
    from work._teae_denominator as d
    left join work._teae_subject_level as s
      on d.{fields['treatment']} = s.{fields['treatment']}
    group by d.{fields['treatment']}, d.N;

  create table work._teae_soc_pt as
    select s.{fields['treatment']}, s.{fields['soc']} as SOC, s.{fields['pt']} as PT,
           count(distinct s.{fields['subject']}) as n,
           (select count(*) from work._teae_events as e
             inner join work._safety_population as p
               on e.{fields['subject']} = p.{fields['subject']}
             where p.{fields['treatment']} = s.{fields['treatment']}
               and e.{fields['soc']} = s.{fields['soc']}
               and e.{fields['pt']} = s.{fields['pt']}) as e,
           d.N,
           case when d.N > 0 then calculated n / d.N * 100 else . end as percent
    from work._teae_subject_level as s
    inner join work._teae_denominator as d
      on s.{fields['treatment']} = d.{fields['treatment']}
    group by s.{fields['treatment']}, s.{fields['soc']}, s.{fields['pt']}, d.N;

  create table work.teae_incidence as
    select * from work._teae_overall
    union all corr
    select * from work._teae_soc_pt;
quit;

/* SOC totals and full zero-event table shells require the SAP/table specification. */
'''

