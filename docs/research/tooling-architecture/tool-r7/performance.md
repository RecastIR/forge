# Local operation cost

[Paired observations](evidence/measure.json) · [Registration jobs](evidence/registration.json) · [Driver](replay.py) · [Table calculation](costs.py)

The full rows below are single operations on the synthetic suite. Each preset had an initial run, five alternating warm pairs and a separate launch trace. Both sides used the same generated workload, two CTest workers and build parallelism two. The incumbent uses the unmodified workflow at integrated main with the native or Release stage isolated. The live worker includes the sealed launch, actual Make and build workflow, registration, execution, evidence checks, admission and publication. The separate R5 arm replays the captured reports only. Both Release paths include incumbent filter generation.

Native Darwin arm64. Wall time runs through exit. CPU and RSS use Darwin wait4, including waited work. RSS is a high-water observation, without summing simultaneous descendants. The last column counts the named shell launches, Make, workflow, configure, build, CTest and fixture commands observed by the independent trace. Internal compiler and utility descendants and shell-only forks are outside this count. The live launcher uses exec. These are local measurements under shared machine load. They predict neither hosted savings nor application test time.

| Preset | Owner | Median wall ms | Range ms | Median CPU ms | Median peak MiB | Counted launches |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| dev | Python | 868.62 | 864.40–872.34 | 998.7 | 26.23 | 108 |
| dev | R7 | 1023.53 | 1016.90–1033.01 | 1132.4 | 26.34 | 98 |
| dev | R5 replay | 55.89 | 54.25–57.02 | 22.2 | 7.44 | 3 |
| sanitize | Python | 1468.94 | 1460.57–1486.31 | 1947.3 | 38.27 | 108 |
| sanitize | R7 | 1633.53 | 1617.81–1709.51 | 2074.8 | 38.41 | 98 |
| sanitize | R5 replay | 56.04 | 54.79–56.48 | 22.7 | 7.48 | 3 |
| release | Python | 782.97 | 781.40–894.03 | 735.9 | 26.12 | 23 |
| release | R7 | 955.90 | 952.13–1014.47 | 886.1 | 26.28 | 17 |
| release | R5 replay | 55.27 | 53.39–60.66 | 21.5 | 6.69 | 3 |

The median R7 wall time minus Python was +155 ms for Dev, +165 ms for Sanitize and +173 ms for Release. Median sealed checkout scans took 115–117 ms. Compare these costs with the launches saved.

## Phase observations

Medians in milliseconds. Python phases come from separate clock probes. The aggregate Python publication includes a separate shell cost. Go source checks overlap some rechecks and exclude the initial staged-source comparison. The sealed checkout scan is timed separately. XML acquisition, validation, I/O and parsing have different boundaries between the two owners. Do not add these columns to reconstruct wall time.

| Python | Configure | Build | Inventory | Validate | CTest | Read and parse | Policy | Summary |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dev | 395.69 | 102.00 | 13.63 | 1.48 | 231.30 | 0.37 | 3.26 | 0.16 |
| sanitize | 541.28 | 99.03 | 13.97 | 1.53 | 703.06 | 0.39 | 3.19 | 0.16 |
| release | 397.71 | 98.77 | 10.59 | 0.65 | 113.91 | 0.13 | 1.38 | 0.14 |

Thirty empty shell publications took 258.77 ms in a separate sample. Native emits two stage records and Release emits one.

| R7 | Sealed scan | Source checks | Configure | Build | Inventory | Validate | CTest | Bind XML | Admit | Recheck | Publish |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dev | 115.42 | 6.39 | 392.71 | 98.11 | 11.71 | 0.92 | 228.81 | 0.13 | 1.39 | 12.58 | 0.46 |
| sanitize | 116.00 | 6.28 | 537.16 | 97.32 | 11.78 | 0.99 | 691.75 | 0.13 | 1.31 | 12.27 | 0.45 |
| release | 116.85 | 5.87 | 400.78 | 100.87 | 9.43 | 0.51 | 112.23 | 0.11 | 0.73 | 12.29 | 0.30 |

## Sealed job costs

One fresh measurement per phase, paid separately from each operation. Bootstrap authenticates and builds the owner. Establishment compiles the worker. The driver removes the private compiler and cache before the first invocation.

| Job phase | Wall ms | CPU ms | Peak MiB |
| --- | ---: | ---: | ---: |
| Synthetic bootstrap | 6362.73 | 15167.4 | 294.77 |
| Synthetic establish | 2562.31 | 5885.4 | 131.52 |
| Synthetic retire | 45.00 | 11.8 | 7.62 |
| Application graph bootstrap | 6040.98 | 14900.2 | 270.84 |
| Application graph establish | 2567.47 | 5766.6 | 125.55 |
| Application graph retire | 46.25 | 11.9 | 7.52 |

## Real application registration

One fresh configuration and compilation at each path. All six builds share one private ThinLTO cache within this job. Order was external first, then standard, so elapsed differences cannot be attributed to the path choice. Inventory time includes both listings for Release. Validation includes binding the command products. Enclosing Make includes its wait for the worker. No application test ran.

| Build | Configure s | Build s | Inventory ms | Validate ms | Source checks ms | Make s | Product paths |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| explicit-dev | 1.66 | 172.14 | 12.47 | 630.60 | 260.04 | 175.35 | 99 |
| explicit-sanitize | 1.67 | 75.46 | 12.75 | 708.65 | 269.60 | 78.83 | 99 |
| explicit-release | 1.57 | 83.58 | 21.49 | 555.97 | 277.45 | 86.56 | 99 |
| standard-dev | 1.63 | 68.82 | 12.65 | 632.20 | 277.26 | 72.00 | 99 |
| standard-sanitize | 1.74 | 79.42 | 13.38 | 732.53 | 379.98 | 83.01 | 99 |
| standard-release | 1.74 | 80.80 | 20.56 | 570.00 | 310.77 | 84.01 | 99 |
