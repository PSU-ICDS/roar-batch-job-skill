# Security policy

## Reporting a vulnerability

Report security issues privately to **icds@psu.edu** (ICDS Client Support; mark the subject "Security: roar-batch-job skill"). Do not open a public issue. Include the affected file, a description of the impact, and, if possible, a minimal reproduction. Do not include a working exploit.

## Scope

This repository contains instructions and scripts that an AI agent may read and execute. Relevant issues include:

- Ways a request or file could make the skill submit, cancel, or delete jobs without confirmation.
- Bypasses of the validators' path, command, or secret screening.
- Scripts that make network calls or execute commands.
- Credentials, individual account names, or non-public cluster details committed to the repository. The site profile should hold only cluster-wide facts.

## Guidance for installers

- Audit any skill before installing it. Skills can direct an agent to read files and run commands.
- Enforce submission gates in the harness or tool permissions, not only in the skill's instructions.
- Never put credentials in the site profile, references, or generated scripts.
