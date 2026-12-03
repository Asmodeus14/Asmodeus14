<!-- ascii:start -->
```text
                   ..:::..
        ...    .:=+****++==-:.
 .-+#%%%#####***#####***+++=--:.
:*@@@%**##*++*#######***+++==--::
 -#@@*+%#- .+#########***++==--:::.
  .+%@#*#+.-########***+++==--::::++-:
     -*%%%#++**###****+++===--::::-+**+=:
        -+*###******++++===--:::::..-+++*+-
           .=*******++==---::::::.  .+*==**+:
             -===+++******+++=======+++=+***-
              .-==-------==++++++***+++++=-:
                ..::::::::...
                      ...
```
<!-- ascii:end -->

**Abhay Singh** — systems engineer. Kernels, compilers, and the tooling around them.

I like building the layer most people take as given. Right now that is a Rust operating system that boots on a real laptop with its own GPU and Wi-Fi drivers, a quantum language whose type checker rejects physically impossible programs, and a CLI that gives a whole Docker Compose stack one clock you can move forward.

```text
~/work $ ls
nyx/           Rust OS · own kernel, Intel GPU and Wi-Fi drivers
chronostack/   one virtual clock for a Docker Compose stack
qclang/        affine types enforce no-cloning at compile time
threatweaver/  zero-execution Windows PE triage, LightGBM
```

---

## Nyx

**An operating system in Rust that runs on a real laptop, not only in an emulator.**

A monolithic `no_std` kernel for x86-64, booted through UEFI, with per-core SMP scheduling, per-process address spaces, and a syscall interface of 65 Linux-numbered calls plus 78 Nyx-native ones. Rust `std` is ported to it (`target_os = "nyx"`), and C and C++ run through musl and libc++.

The drivers are where most of the work went. Nyx has its own Intel GPU stack — blitter, display control, and a Gen9 3D engine with hand-encoded shaders that composites the Meridian desktop — and its own RTL8168 Ethernet and Intel Wi-Fi (WPA2) drivers, with TCP/IP from smoltcp and HTTPS from rustls on top of the `std` port. On the test laptop it fetches `https://google.com` over its own Wi-Fi driver.

It also treats a quantum processor as a device: circuits run on a local simulator or on IBM and IonQ cloud hardware, and the kernel refuses by construction to label simulator output as hardware.

- **Working** — UEFI boot, paging, SMP, NVMe + ext4, Intel GPU 2D/3D, Meridian desktop, I2C-HID touchpad, Ethernet, Wi-Fi, HTTPS, quantum providers
- **Experimental** — GPU compositing and text (a boot's first scene can hang; recovered by engine reset, cause open), AHCI, USB HID
- **Next** — QEMU boot test in CI, checked user-memory copies with SMEP/SMAP back on, page refcounts and TLB shootdown, wait queues instead of polling
- **Status** — pre-alpha; developed against one Comet Lake laptop, also boots in QEMU

[Repository](https://github.com/Asmodeus14/Nyx) · [Architecture](https://github.com/Asmodeus14/Nyx/blob/master/docs/ARCHITECTURE.md) · [Run it in a Codespace](https://codespaces.new/Asmodeus14/Nyx?devcontainer_path=.devcontainer%2Fdemo%2Fdevcontainer.json) · [Firmware](https://github.com/Asmodeus14/Nyx-Firmwares)

## ChronoStack

**Stripe Test Clocks for a Docker Compose stack.**

Trials, renewals, retention purges, and webhook retries are some of the least-tested code in a SaaS product, because testing them means waiting or faking timestamps. ChronoStack runs a copy of your Compose project on one virtual clock: `chronostack advance 14d` moves Postgres, Redis, and your services forward together, stops at each scheduled time to run the jobs you declared, then probes every service to confirm it sees the new time.

The clock is a small C library loaded with `LD_PRELOAD`, so wall-clock reads in Postgres, Redis, Node, Python, the JVM, Ruby, PHP, and .NET return virtual time without code changes — at about 10–26 ns per read in the published benchmarks. A single `clockd` container is the only writer. Scenarios script an advance-and-verify run into a repeatable test with a report, and the CLI doubles as a local MCP server.

- **Status** — alpha (`v0.1.0-alpha.10`); CI on Linux x86_64/arm64 and macOS, installers for Homebrew and Scoop

[Repository](https://github.com/Asmodeus14/ChronoStack) · [Getting started](https://github.com/Asmodeus14/ChronoStack/blob/main/docs/GETTING_STARTED.md) · [Releases](https://github.com/Asmodeus14/ChronoStack/releases)

## QCLang

**A language whose type system enforces the no-cloning theorem.**

Qubits cannot be copied, and measuring one destroys the state. Most quantum SDKs only notice at runtime. In QCLang, quantum bindings are affine — consumed on use — so reassigning a qubit or using it after measurement is a compile error with a diagnostic. Rust-inspired syntax with structs, tuples, and type aliases; classical `if`/`for`/`while` interleave with quantum operations; the backend emits OpenQASM 2.0. It also runs inside Nyx as the QCLang studio.

[Repository](https://github.com/Asmodeus14/qclang) · [Releases](https://github.com/Asmodeus14/qclang/releases)

## ThreatWeaver

**Research prototype for static, zero-execution Windows PE triage.**

Executables are parsed as data in isolated workers with per-file time and memory caps, then scored by a calibrated LightGBM detector on the official EMBER2024 features, with exact TreeSHAP explanations per file. On the EMBER2024 test split (≈180k files, all later than the training data) it reaches 0.998 ROC-AUC and 95.9% detection at 1% FPR. The README is just as specific about where it falls short — evasive Win64 malware is mostly missed — and every figure traces to an evaluation artifact in the repo. Analyst-feedback retraining behind a regression gate is experimental.

[Repository](https://github.com/Asmodeus14/ThreatWeaver)

---

## Upstream

Merged fixes in other projects, mostly date arithmetic that went wrong at month or retention boundaries:

- **[twentyhq/twenty#30461](https://github.com/twentyhq/twenty/pull/30461)** — trash cleanup deleted records a day before the retention period ended
- **[Worklenz/worklenz#960](https://github.com/Worklenz/worklenz/pull/960)** — monthly "Nth weekday" recurrences were computed from the wrong week
- **[chrisvel/tududi#2101](https://github.com/chrisvel/tududi/pull/2101)** — last-weekday recurrences skipped a month when they fell on the 29th–31st

## Also built

- **[Vantage](https://github.com/Asmodeus14/Vantage)** — repository analysis that gives findings an identity across runs, so a second scan reports what was fixed, what is new, and what came back; SARIF export · [API](https://github.com/Asmodeus14/vantage-backend) · [Live](https://vantage67.vercel.app)
- **[Naomi](https://github.com/Asmodeus14/naomi)** — local-first memory assistant for Android, in Kotlin
- **[OpenForge](https://github.com/Asmodeus14/OpenForge)** — collaboration platform with project ownership held in Solidity contracts; the backend verifies wallet signatures and treats the chain as authoritative · [Contracts](https://github.com/Asmodeus14/OpenForge-Contracts) · [Backend](https://github.com/Asmodeus14/OpenForge-Backend)

## Toolbox

| Area | Used in my repositories |
|:--|:--|
| **Systems** | Rust (`no_std` and `std`), C, x86-64, UEFI, ACPI, NVMe, Intel GPU, QEMU |
| **Compilers** | type checking, affine types, OpenQASM 2.0 |
| **Infrastructure** | Docker Compose, `LD_PRELOAD` shims, GitHub Actions, Homebrew and Scoop packaging, MCP |
| **ML & security** | Python, LightGBM, EMBER2024, TreeSHAP, YARA |
| **Applications** | TypeScript, Next.js, React, FastAPI, PostgreSQL, Solidity, Kotlin |

## Public code

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/Asmodeus14/Asmodeus14/Dump/assets/stats-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/Asmodeus14/Asmodeus14/Dump/assets/stats-light.svg">
  <img alt="Language distribution and activity across public repositories" src="https://raw.githubusercontent.com/Asmodeus14/Asmodeus14/Dump/assets/stats-dark.svg" width="100%">
</picture>

Generated daily by a GitHub Action in this repository, so it does not depend on a third-party stats service.

## Interests

Kernel and driver development · type systems that make invalid states unrepresentable · testing behaviour that only shows up over time · the Rust/C boundary in freestanding code · what an OS looks like when some of its hardware is not classical

---

[Portfolio](https://portfolio-psi-nine-95.vercel.app) · [LinkedIn](https://www.linkedin.com/in/abhay-singh-323b21279/) · [ORCID](https://orcid.org/0009-0003-9571-7636) · [Email](mailto:singhabhay3145@gmail.com)
