# Quality targets: where they stand

Targets come from section 4 of the architecture document. "Small sample" means the number is
real but too small to generalise from.

| Target | Result | Status |
|---|---|---|
| Normal API calls, 95% under 500 ms | slowest path 22.8 ms on the owner's PC | met, almost empty account |
| Backend test coverage at least 85% | about 95% | met |
| Access rules tested | other-user tests for every owned resource | met |
| Retrieval: right passage in top 5, at least 85% | 8 of 8 in top 4 | met, small sample |
| Citations refer to retrieved passages | enforced in code | met (they can still be misread) |
| Skill extraction F1 at least 0.80 | resume 1.00 (4 cases); job score not recorded | partly shown, small sample |
| Accessibility: keyboard, labels, contrast | automated rules and contrast test pass | manual keyboard check not yet reported |
| Restart loses no data; failed jobs retry | data in PostgreSQL; retry tested | met |

## Security measures
Argon2id passwords, server-side sessions, CSRF token and origin check, per-user query filters,
upload checks, separate parsing process, content security policy, request size and rate limits.

## Accepted risks and limits
- pillow CVE-2026-137940 (crash in image arithmetic): installed by fastembed, never used on images here.
- Rate limits and the login limit are kept in memory and reset on restart.
- Prompt injection is reduced, not removed.
- Uploaded files are not encrypted by the app: use Windows device encryption.
- Served over http on 127.0.0.1 only. Do not expose it to a network without HTTPS
  and COOKIE_SECURE=true.
