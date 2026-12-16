/* 合成演示主 ORR 分析程序来源材料 */
/* 本文件仅演示源码登记和敏感性准备检查，不含患者数据，也未在 SAS 中验证。 */
/* 研究假设：IRC / Lugano 2014 / FAS。所有变量编码和分析口径均须由专家确认。 */

/* 预期输入：获批环境中的 ADaM ADSL 与 ADRS。 */
/* 当前材料包不含数据集，不能运行并产生数值结果。 */

proc sort data=adam.adsl out=work.adsl_sorted;
    by USUBJID;
run;

proc sort data=adam.adrs out=work.adrs_sorted;
    by USUBJID;
run;

/* 主分析人群：FAS。标准、评估者、BOR 参数和应答编码须对照获批 SAP 确认。 */
data work.primary_orr_input;
    merge work.adrs_sorted(in=in_adrs)
          work.adsl_sorted(in=in_adsl keep=USUBJID FASFL IRCEVFL TRTAN TRTA);
    by USUBJID;
    if in_adrs and in_adsl;
    if FASFL = 'Y';
    if upcase(RSEVAL) = 'IRC';
    if upcase(RSMETHOD) = 'LUGANO 2014';
    if upcase(PARAMCD) = 'BOR';
    /* TODO: 依据获批 SAP 确认 BOR 记录唯一性、NE/缺失处理及 CR/PR 应答定义。 */
run;

/* TODO: 在规则和字段确认后编制应答人数、分母、ORR、精确置信区间及 BOR 表格。 */
/* TODO: 按获批 TFL 表壳补充靶病灶最大变化和各访视肿瘤缩小输出（如适用）。 */
/* 当前文件是主分析程序的演示骨架，不是已完成的统计分析程序。 */
