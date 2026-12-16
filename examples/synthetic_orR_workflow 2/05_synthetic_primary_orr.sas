/* Synthetic primary ORR analysis source, for static review only. */
/* Primary analysis: IRC / Cheson 2007 / FAS. No subject rows are embedded. */
/* The workbench candidate generated from this file is a separate review artifact. */
libname adam "/CHANGE/TO/SYNTHETIC/ADAM/PATH";

/* The analysis population, assessor, response coding and denominator are defined in 03_synthetic_sap.txt. */
data work.primary_orr;
  set adam.adsl;
  if FASFL='Y';
  /* RESP is the synthetic binary CR/PR response indicator. */
run;

/* Summary steps are shown for program interpretation, not SAS execution validation. */
proc freq data=work.primary_orr;
  tables RESP / binomial(level='1') alpha=0.05;
  exact binomial;
  title "Synthetic primary ORR - IRC / Cheson 2007 / FAS";
run;

/* Sensitivity variants must change only the SAP-specified population/criteria. */
/* The workbench demo computes all four proportions locally from the uploaded fixed synthetic fixture. */
