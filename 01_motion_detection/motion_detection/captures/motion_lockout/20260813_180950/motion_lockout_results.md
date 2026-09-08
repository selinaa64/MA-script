# Motion Detector Lockout Results

| Run | Nominal Δ | Label Δ [s] | M1 Label→Zigbee [s] | Effective attempt Δ [s] | M2 Zigbee | M2 API | Zigbee Δ [s] | Result |
|---|---:|---:|---:|---:|:---:|:---:|---:|---|
| D160 R01 | 160 s | 160.664 | 2.360 | 158.304 | No | No | - | Suppressed |
| D160 R02 | 160 s | 160.667 | 1.977 | 158.690 | No | No | - | Suppressed |
| D180 R01 | 180 s | 180.794 | 1.916 | 178.879 | No | No | - | Suppressed |
| D180 R02 | 180 s | 180.793 | 5.761 | 175.031 | No | No | - | Suppressed |
| D190 R01 | 190 s | 190.827 | 2.213 | 188.614 | Yes | Yes | 190.814 | Detected |
| D190 R02 | 190 s | 190.745 | 2.307 | 188.438 | Yes | Yes | 189.247 | Detected |

## Summary

- **D160:** 0/2 second motions detected.
- **D180:** 0/2 second motions detected.
- **D190:** 2/2 second motions detected.

The latest unsuccessful second-motion attempt occurred **178.879 s** after the first observed Zigbee motion event (D180 R01).

The earliest successful second-motion attempt occurred **188.438 s** after the first observed Zigbee motion event (D190 R02).

Thus, within the temporal resolution of this experiment, recovery of motion detection is bracketed between **178.879 s and 188.438 s**.

> `Effective attempt Δ` is calculated as `T_M2,label - T_M1,zigbee`. It therefore measures when the second physical motion attempt was initiated relative to the first observed Zigbee motion event.
