# Customization checklist

Complete this checklist before any unit uses the skill. The skill refuses to mark a job as ready until the site profile is fully configured.

This is the short version. `CUSTOMIZING.md` at the root of the template repository explains each step, including where to find every profile value, how to write unit tests, verification with AI tools, upgrades, rollback, and troubleshooting.

## File ownership

| Kind | Files | Who edits |
|---|---|---|
| **Portable** | `SKILL.md`, `scripts/*.py`, `assets/slurm-template.sh`, `references/request-schema.md`, `references/customization-checklist.md` | Template maintainers only. Contribute changes upstream. |
| **Template** | `assets/site-profile.template.yaml`, `references/site-policy.template.md`, `references/slurm.template.md` | Do not edit. Copy them to create unit-owned files. |
| **Unit-owned** | `assets/site-profile.yaml`, `references/site-policy.md`, `references/slurm.md`, `references/examples.md`, and `tests/unit/` | The adopting unit. |

Do not weaken the safety rules in `SKILL.md` or the validators to get a request through. Fix the profile, or propose a change upstream.

## Steps

- [ ] 1. Fork or copy a **tagged release** of the template into a unit-owned repository. Record the release version.
- [ ] 2. Choose a license for your copy and record the owner, following your institution's rules.
- [ ] 3. Copy the template files:
  ```bash
  cd .agents/skills/roar-batch-job
  cp assets/site-profile.template.yaml assets/site-profile.yaml
  cp references/site-policy.template.md references/site-policy.md
  cp references/slurm.template.md references/slurm.md
  ```
- [ ] 4. Get verified values from your HPC center or its documentation. Useful commands on the cluster:
  ```bash
  sinfo -s                                     # partitions
  scontrol show partition NAME                 # partition limits
  sacctmgr show assoc user=$USER format=Account,Partition,QOS
  sacctmgr show qos format=Name,MaxWall,MaxTRESPU
  scontrol show node NODE | grep -E 'CPUTot|RealMemory|Gres'
  sbatch --version
  ```
- [ ] 5. Fill in `assets/site-profile.yaml`. List only partitions, accounts, and QoS values your unit may use.
- [ ] 6. Fill in `references/site-policy.md` and the site-specific section of `references/slurm.md`.
- [ ] 7. Replace every `REPLACE_WITH_` placeholder, then validate the profile:
  ```bash
  python3 scripts/validate_profile.py
  grep -rn REPLACE_WITH_ assets/site-profile.yaml references/site-policy.md references/slurm.md
  ```
- [ ] 8. Add unit-specific positive and negative cases under `tests/unit/cases/`, with expectations in `tests/unit/expected/`. They run against your real `assets/site-profile.yaml`. Generate the expected scripts with `UPDATE_EXPECTED=1 python3 tests/run_tests.py`, review them, and commit them.
- [ ] 9. Render representative CPU, GPU, array, multi-node, and container jobs and check them with `sbatch --test-only` (or the center's equivalent).
- [ ] 10. Have a domain user and an HPC administrator review the generated scripts.
- [ ] 11. Keep `policies.allow_submission: false` until the review is complete and your adapters enforce a confirmation gate.
- [ ] 12. Test in each AI tool your users have: the skill activates for batch-job requests, asks instead of guessing, and never submits.
- [ ] 13. Publish internally with an owner, version, `policy_last_verified` date, and support channel.

## Ongoing maintenance

- Re-verify the profile whenever Slurm configuration, modules, storage policy, accounts, or security requirements change, and update `policy_last_verified`.
- Treat changes like operational configuration: pull requests, review, `python3 tests/run_tests.py` in CI, and release notes.
