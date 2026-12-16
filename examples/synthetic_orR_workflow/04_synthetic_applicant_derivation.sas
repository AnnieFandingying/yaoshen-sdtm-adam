/* SYNTHETIC-ONLY applicant derivation source for workbench parsing */
/* No subject records are embedded. This source is illustrative, not executable. */
%include "&setup/source2";
%sdtm_merge_supp(lib=sdtm, domain=DM);

/* Illustrative ADSL derivations. Confirm actual study rules before use. */
data adam.adsl;
  set sdtm.dm;
  length FASFL IRCEVFL $1;
  /* FASFL and IRCEVFL would be derived from confirmed protocol criteria. */
  if not missing(USUBJID) then FASFL='Y';
  /* Synthetic sample only. Real evaluability requires baseline and post-baseline review. */
  if not missing(USUBJID) then IRCEVFL='Y';
run;

/* Response variables are supplied only in the separate synthetic fixture CSV. */
/* The demo data file is not read by this applicant-source review program. */
