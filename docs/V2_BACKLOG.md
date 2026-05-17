# V2 Backlog — Lead Routing Flow

The V1 build of `Lead_BeforeSave_GeoScoreRouting` shipped 2026-05-17, deployed Active to `salesforce-dev`, and verified routing 3 test Leads correctly (US/80→Senior_AE_NA, UK/50→SDR_EMEA, Japan/90→APAC_Unrouted).

Self-scored 84/110 against the rubric in `CLAUDE.md` — below the 88 deployment gate. The Flow is functionally correct for normal volume; the items below are real production gaps that V2 should address before this is bulk-load safe.

Full scoring breakdown in [`lead-routing-rubric-score.md`](./lead-routing-rubric-score.md).

## V2 work items

### 1. Bulk safety: collapse 5 recordLookups into 1 — **highest impact**

**Problem:** The Flow runs 5 `Get Records` on the `Group` object per Lead (one per queue). With 251+ Leads in a single DML transaction this hits the governor limit (`Too many SOQL queries: 101`) and the entire batch fails.

**Fix:** Create a `Queue_Routing_Map__mdt` Custom Metadata Type with fields `Country_Bucket__c` (NA/EMEA/APAC), `Tier__c` (Senior/SDR/Unrouted), `Queue_Developer_Name__c`. Seed 5 records (one per current queue). Replace the 5 recordLookups with a single Get Records on the Custom Metadata, then resolve the Queue ID by looking up `Group.DeveloperName` once based on the chosen mapping.

**Rubric impact:** Bulk safety 15→20, plus Bypass+governance 13→16 (Custom Metadata for config).

### 2. Entry conditions on `<start>`

**Problem:** The Flow fires on every Lead save (insert + every update), even when `Country` and `Lead_Score__c` didn't change. Wasteful for the typical "edit a phone number, save Lead" workflow.

**Fix:** Add `<filterFormula>` or `<filters>` to the `<start>` element to only run when `ISCHANGED(Country) || ISCHANGED(Lead_Score__c) || ISNEW()`.

**Rubric impact:** Trigger correctness 17→20.

### 3. Fault paths on the recordLookups

**Problem:** None of the 5 recordLookups have `<faultConnector>`. If a queue lookup fails (e.g., queue deleted, DeveloperName changed), the Flow throws an unhandled exception and the Lead save fails with a cryptic error.

**Fix:** Add a fault path from each lookup to a shared "log + skip routing" error handler (Email Alert to admin, or a custom log object insert via after-save subflow).

**Rubric impact:** Error handling 10→15.

### 4. Permission set for `Lead_Score__c` field-level security

**Problem:** Discovered during Task 11 verification — `Lead_Score__c` deployed cleanly but System Administrator didn't auto-get FLS. Insert via `sf data create` returned `INVALID_FIELD` until FLS was manually granted. Non-admin users will have the same issue.

**Fix:** Create `Flow_Factory_User.permissionset-meta.xml` granting Read/Edit FLS on `Lead.Lead_Score__c` and CRUD on Lead (Read minimum). Assign to relevant profiles or users.

**Rubric impact:** Out of rubric scope but production-blocking for non-admin users.

### 5. Document Draft→Active deploy lifecycle

**Problem:** The plan and CLAUDE.md describe the Draft-first pattern but the project itself doesn't have a `DEPLOY.md` or equivalent showing the actual two-step `sf project deploy` commands used. Future maintainers re-deploying after edits will have to reverse-engineer the procedure.

**Fix:** Add `docs/DEPLOY.md` with the exact commands run during V1 deploy and what to do for incremental Flow updates.

**Rubric impact:** Naming + activation 14→15.

### 6. Persist test scenarios

**Problem:** The 3 test Lead scenarios (US/80, UK/50, JP/90 → expected queues) live in the LinkedIn draft and in conversation history, but not as repeatable test fixtures.

**Fix:** Add `docs/test-scenarios.md` with the full insert/assert matrix, OR (better) add a Salesforce Flow Test using `sf flow run test` so the verification can be automated post-deploy.

**Rubric impact:** Bypass+governance 16→20 (test scenarios documented).

---

## Projected V2 score after all fixes: ~100/110

| Item | V1 | V2 |
|---|---|---|
| Trigger correctness | 17 | 20 |
| Bulk safety | 15 | 20 |
| Element design | 20 | 20 |
| Error handling | 10 | 15 |
| Naming + activation | 14 | 15 |
| Bypass + governance | 13 | 20 (with #1 + #6 fixes — wait, need #6 + Custom Metadata; recount when fixing) |
| **Total** | **84** | **~100** |

## Estimated V2 effort

- Item 1 (bulk safety + Custom Metadata): ~2 hours
- Item 2 (entry conditions): ~15 min
- Item 3 (fault paths): ~30 min
- Item 4 (permission set): ~30 min
- Item 5 (DEPLOY.md): ~15 min
- Item 6 (test scenarios doc): ~15 min

**Total: ~3.5 hours.** Roughly the same as the V1 build itself.
