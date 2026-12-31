# DriveTestAnalysis rules for 5G downlink logs

## Detect deviations in DL throughput

Use the network’s observed throughput trend as the reference. Within an active DL transfer, check both abrupt changes from nearby pre-event samples and sustained underperformance against other samples at comparable RSRP. Compare like test phases, carrier bandwidth, active CA configuration and offered load where available. Where a configuration changes, show the change and use separate baselines where the data permits. Exclude idle samples, gaps and test boundaries from drop calculations.

For a sustained event, compare its median throughput with the median and spread of comparable samples outside the event. State the comparison window or RSRP range, sample counts, typical throughput, observed throughput and percentage change when the reference is positive. If comparable samples are sparse, use the local time trace and state the limitation. Group consecutive affected samples into timed intervals. A low absolute throughput alone is insufficient to flag an event.

Distinguish a slowdown that tracks worsening coverage from an additional deviation at the same RSRP. Apply the signatures below to the observed change. Report overlapping signatures and preserve unexplained events when the available counters do not identify a candidate cause.

| RSRP | Interpretation during a throughput decline |
|---|---|
| Below −105 dBm | Potential coverage limitation when throughput declines as RSRP weakens. Check for additional deterioration relative to peers at the same RSRP. |
| −105 to −100 dBm inclusive | Intermediate RSRP |
| Above −100 dBm | Good RSRP. Check DL MCS for potential downlink interference. |

Flag **potential downlink interference** when throughput departs materially below trend at good RSRP and reported DL MCS is low relative to its local or comparable-RSRP baseline. For a dip, compare MCS with nearby pre-dip samples at similar RSRP where available. Report the observed MCS values and any CQI or DL SINR evidence available. No fixed low-MCS cutoff has been specified.

If the exported MCS tracks throughput by an exact formula, retain the downlink-interference flag and mention that MCS provides no independent corroboration. In LogFile Sample 2.xlsx, reported MCS equals DL throughput in Mbps divided by 25 across all 637 samples.

## Potential uplink interference

During an active DL transfer, flag **potential uplink interference** when DL throughput falls materially below its trend at comparable RSRP and UL BLER rises above its local baseline over the same interval. Compare DL MCS, DL BLER, RB utilization and slot utilization with their usual values at similar RSRP. The flag is strongest when these DL measurements follow their usual trends and UL BLER is the standout change. Apply across all RSRP bands. Preserve any overlapping coverage flag. Where counters are missing or multiple metrics deteriorate, state the uncertainty.

Report the affected PCI, timestamps, comparison samples and UL BLER before, during and after the event when available. Highlight whether throughput recovers as UL BLER returns to baseline. Treat the pattern as a candidate cause. Where available, check cell-side UL interference or noise rise and UE power headroom to distinguish interference from an uplink power limitation.

Log 5 example: on PCI 214 from 11:19:49 to 11:20:02, median DL throughput was 66 Mbps and UL BLER was 38.5%. The 191 PCI 432 samples at the same observed RSRP values had medians of 120 Mbps and 9.4%. Median DL BLER, MCS, RB utilization and slot utilization were comparable across the two groups.

## Sudden throughput drops

For one-second logs, retain a 30% fall from a positive preceding throughput as an initial sudden-drop screen. Report the absolute change in Mbps as well. Judge the drop against local variability and test activity, especially at very low rates. A gradual, sustained deviation can qualify without crossing the one-second screen. State the sampling interval and criteria used.

Compare the RSRP change over the same interval. As an initial tolerance, call changes within ±2 dB stable. Highlight drops with stable or improving RSRP. For each highlighted event, check whether MCS fell, remained stable, or was unavailable. When RSRP and MCS stay stable during a throughput drop, check UE RB allocation, slot utilization and UL BLER. Flag the drop as unexplained if the available counters offer no explanation. Stable RSRP with falling MCS warrants further investigation; apply the downlink-interference rule above when its conditions hold. If RSRP also weakens materially, classify the drop as consistent with the coverage trend, while checking whether it is unusually large for the resulting RSRP.

On the throughput-versus-RSRP plot, mark the post-drop samples and compare them with throughput observed at similar RSRP. Use timestamps to distinguish a sudden change from a persistently low level. A drop can be abrupt while still ending at a throughput typical for that RSRP.

## Potential cell congestion or competing users

During an active downlink transfer, flag a concurrent drop in throughput and the test UE’s allocated RBs or share of RBs as **potential cell congestion or competing users**. Check RSRP and MCS at onset and during recovery. Stable or improving RSRP, a modest MCS change, and a subsequent rise in throughput alongside UE RB allocation strengthen the interpretation. Report the before, dip and recovery values where available.

Use the counter definition to distinguish UE allocation from cell-wide DL PRB utilization. If scope is unknown, report the observed co-movement and qualify the flag as conditional on a UE-level counter. A fall in cell-wide utilization alone does not establish competition. If available, check cell-wide DL PRB load and the number of other active DL UEs over the same interval.

In Log 3, throughput went from 500 to 200 Mbps at 11:16:04 as reported RB utilization went from 85 to 45 and RSRP improved from −88 to −83 dBm. At 11:16:18, throughput reached 451 Mbps and RB utilization reached 91 while MCS was close to its dip-onset value (18.04 versus 17.80).

## Potential transport or backhaul bottleneck

During a sustained DL transfer, flag a drop in throughput and UE-scheduled slot utilization on a serving cell, especially around a PCI change, when RSRP and RB allocation remain healthy. Report any change in DL MCS. A sustained throughput loss at comparable MCS and RSRP supports the transport hypothesis. If MCS also deteriorates materially, investigate radio and scheduling contributions alongside transport. Check the slot counter's scope and denominator. If unknown, report the counter as observed and qualify the scheduling interpretation.

Compare the pre-change baseline, the target-cell interval and the return or recovery. Plot throughput and slot utilization over time with the serving PCI marked. Report whether the pattern persists beyond the transition, whether slots and throughput recover together, and whether repeated visits show the same behavior. Use cell-to-gNB and site mapping before attributing the event to a different gNB or backhaul path.

Investigate transport congestion, shaping or a transport configuration mismatch as hypotheses. When network-side data is available, align transport interface utilization, queue drops and QoS policer counters with offered DL traffic, data arriving at the gNB and the UE's DL buffer occupancy. A persistently backlogged UE queue with few scheduled slots also warrants a RAN scheduler and cell-load check.

In Log 4 at 11:16:26, PCI changed from 432 to 373, throughput fell from 480 to 160 Mbps and slot utilization fell from 92 to 55. RSRP improved from −87 to −80 dBm, RB utilization rose from 81 to 89, and MCS declined from 19.20 to 16.24. At the return to PCI 432, throughput rose from 174 to 300 Mbps while slot utilization changed from 64 to 61. Flag the target-cell interval for transport investigation and record the low slots continuing on the return cell.

## Potential MIMO configuration issue on a serving PCI

Flag **suspected DL MIMO misconfiguration** when the UE reports exactly one DL MIMO layer on every observed active DL sample on a serving PCI, including during good coverage for this check (RSRP strictly above −105 dBm). Check all visits and all RSRP levels for that PCI in the log for any multi-layer sample. A temporary switch to one layer on a PCI that also delivers multiple layers is a separate event. This PCI-level check can trigger even without a sudden throughput drop.

Report the one-layer count and total, the number of samples above −105 dBm, RSRP range, visit duration and number of visits. Identify missing layer readings explicitly and qualify an all-samples claim when data is incomplete. Use serving frequency or cell identity as well as PCI when available to distinguish cells that reuse a PCI. A short or single visit limits confidence that the condition persists.

Where the same UE uses multiple layers on another cell at comparable RSRP, compare throughput, MCS, RB and slot utilization, and BLER. Check UE-reported rank against scheduled PDSCH layers and the cell’s configured maximum DL layers to distinguish a configuration limit from rank adaptation.

NW5 example: PCI 195 reported one layer on all 31 samples over one 31-second visit, with RSRP from −99 to −88 dBm. The same UE used two layers on PCI 277 before and after the visit. Flag PCI 195 for a DL MIMO configuration check.

## Radio measurements against RSRP

Plot DL throughput, MCS, RB utilization and slot utilization against RSRP wherever those counters are available. Include DL and UL BLER panels when available and show their time traces for suspected interference. Use the same RSRP range, coverage cutoffs and event markers across panels, with a separate labelled vertical scale for each metric. Plot the observed throughput baseline at comparable RSRP where samples support it, show the spread where useful, and mark the deviations. Summarize affected samples and intervals by signature or RSRP band, with denominators and any overlapping flags clearly identified. Retain the time view around PCI changes or sustained drops to show sequence and recovery. Describe associations as diagnostic leads and qualify interpretations that depend on counter scope.
