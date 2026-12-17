# Final submission checklist (Sunday)

**12:00 feature freeze** - only bug fixes after this.
- [ ] `git tag v1.0` on the commit you demo; push tags.

**16:00 drafts in** (Bhavagna technical, Diksha AWS + costs + AI tools).

**18:00 review together**
- [ ] Every feature in the writeup and video really works in the deployed build
- [ ] `TEST_REPORT.md` updated with your own runs (deployed smoke test output pasted)
- [ ] `docs/VALIDATION_PROCEDURE.md` tables filled with measured numbers or "not measured"
- [ ] `AI_USAGE.md` complete and honest; AI tools named in the writeup
- [ ] `THIRD_PARTY_NOTICES.md` complete; music licence saved
- [ ] Secret scan: `git grep -nE "AKIA[0-9A-Z]{16}|aws_secret_access_key|BEGIN (RSA|PRIVATE)"` finds nothing; no `.env` committed
- [ ] No private recordings in the repo (`git ls-files | Select-String "\.mp4|\.mov|\.webm"` returns nothing)
- [ ] Repo history starts after 17 Dec 08:00 IST and is genuine
- [ ] Repository set to **Public**; README renders; links work
- [ ] YouTube link: under 3:00, unlisted/public, opens signed out
- [ ] Each teammate can explain their part without notes

**By 21:00** - one eligible member submits on the official form; save the confirmation screenshot/email.
After judging: clean up AWS (`docs/AWS_DEPLOYMENT.md` §14).
