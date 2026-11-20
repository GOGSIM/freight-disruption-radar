# W16 final router benchmark — component candidate

Fresh optimized native measurements are prepared after runtime correctness and
the freeze inventory are committed. This file will record the actual clean code
revision and independently recalculated results before publication. It does not
claim final joint release acceptance while W15 integrations remain open.

Method: existing benchmark driver, full EU v2 (148844 states / 162787 directed
transitions), six directions, both launch orders; dev-mini forward/reverse/zero
control. Three warmups, 30 isolated sequential samples per algorithm/case.
Before=Dijkstra, after=A* on identical inputs; no revision speedup or default
change. Timing includes pybind call/search/conversion, excludes IO/validation.
P95 uses nearest rank `ceil(0.95*n)`. Process high-water memory includes Python,
snapshot/audit/native/results; a zero delta is not proof of memory improvement.
No machine-dependent CI thresholds; W13/W15 raw evidence stays untouched.
