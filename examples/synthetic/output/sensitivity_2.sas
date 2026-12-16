/* 敏感性分析2 */
/* 目的：评估排除基线后无评估的受试者对结果的影响 */
/* 基础程序：main_orr_analysis.sas */
/* 修改依据：SAP 9.2.2节 敏感性分析2 */
/* 修改内容：更换分析人群 */

/* 主要ORR分析程序 - 合成示例 */
/* 分析人群：FAS (Full Analysis Set) */
/* 评估标准：RECIST 1.1 */

* Step 1: 读取ADaM数据集;
data adrs_analysis;
    set adam.adrs;
    * 筛选FAS人群;
    where EVALFL = 'Y';
    * 筛选肿瘤缓解评估记录;
    where also PARAMCD in ('OVRLRESP', 'BOR');
    * 筛选RECIST 1.1评估;
    where also RSMETHOD = 'RECIST 1.1';
run;

* Step 2: 计算最佳总体缓解(BOR);
proc sort data=adrs_analysis;
    by USUBJID PARAMCD ADT;
run;

data bor_calculation;
    set adrs_analysis;
    by USUBJID PARAMCD;

    * 保留每个受试者的最佳缓解;
    if PARAMCD = 'BOR' then do;
        if AVALC in ('CR', 'PR') then RESPONDER = 1;
        else RESPONDER = 0;
    end;

    if last.USUBJID;
    keep USUBJID AVALC RESPONDER TRTPN TRTP;
run;

* Step 3: 计算ORR及95%置信区间;
proc freq data=bor_calculation;
    tables TRTP*RESPONDER / nocol nopct;
    by TRTPN;
    output out=orr_summary binomial;
run;

* Step 4: 计算Clopper-Pearson精确置信区间;
proc sql;
    create table orr_final as
    select
        TRTP as Treatment,
        sum(RESPONDER) as Responders,
        count(*) as Total,
        calculated Responders / calculated Total * 100 as ORR_Percent format=5.1,
        /* 置信区间计算省略，实际使用PROC FREQ的BINOMIAL选项 */
        . as Lower_CI format=5.1,
        . as Upper_CI format=5.1
    from bor_calculation
    group by TRTPN, TRTP;
quit;

* Step 5: 输出结果;
title "敏感性分析2：ORR (疗效可评价集, RECIST 1.1)";
proc print data=orr_final noobs;
    var Treatment Responders Total ORR_Percent Lower_CI Upper_CI;
run;
