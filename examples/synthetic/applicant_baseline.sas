/* SYNTHETIC REVIEW FIXTURE ONLY. Not a validated applicant program.
   This example deliberately includes an age overwrite and subject deduplication
   so reviewers can inspect the Agent's static risk hints. Do not use for QC.
   ADAM.ADSL refers to the synthetic dataset loaded by load_synthetic.sas. */

data work.baseline_input;
  set adam.adsl;
  where FASFL = 'Y';
  if AGE = 18 then AGE = 19; /* Deliberate review issue: changes observed age. */
run;

proc sort data=work.baseline_input out=work.baseline_unique nodupkey;
  by USUBJID;
run;

proc means data=work.baseline_unique n mean std median q1 q3 min max;
  class TRTAN;
  var AGE;
run;

proc freq data=work.baseline_unique;
  tables TRTAN * SEX / missing;
run;
