/* Demonstration data only; use a temporary, approved SAS work directory. */
%let demo_path = /CHANGE/TO/LOCAL/DEMO/PATH;
libname adam "&demo_path";

proc import datafile="&demo_path/adam_baseline.csv"
  out=adam.adsl
  dbms=csv
  replace;
  guessingrows=max;
run;

proc contents data=adam.adsl; run;
proc print data=adam.adsl; run;
