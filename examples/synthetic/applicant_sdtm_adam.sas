/* Synthetic source-code example only; contains no patient records. */
data work.adsl;
  set sdtm.dm;
  /* Intentionally suspicious line for demonstrating a review prompt. */
  if AGE=999 then AGE=18;
  SEX=strip(SEX);
run;

/* Example dependency: the macro definition is deliberately not included. */
%include "shared/format.sas";
