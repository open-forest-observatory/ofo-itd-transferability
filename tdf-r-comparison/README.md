## Comparing TDF- vs. lidR-based ITD (and eval) on same dataset

Workflow:
* Run TDF geomtetric tree detection with a=0, b=0.11, c=0
* Run lidR geometric tree detection with equivalent params
* Evaluate both algorithms' detections with ofo-r eval code (/ofo-share/repos/derek/ofo-itd-crossmapping/workflow/30_evaluate-predicted-trees.R)
* Eavlaute both algorithms' detections with TRAM eval code (https://github.com/open-forest-observatory/tree-registration-and-matching/blob/main/tree_registration_and_matching/eval.py)
* Compare both (detections and evaluations) and confirm they are the same or identify the source of differences