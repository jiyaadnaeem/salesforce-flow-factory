# Lead_BeforeSave_GeoScoreRouting — Rubric Score

Deployed to `salesforce-dev` on 2026-05-17. Active, verified routing 3 test Leads correctly.

| Category | Item | Pts | Awarded | Notes |
|---|---|---|---|---|
| 1. Trigger correctness | Right Flow type | 5 | 5 | Before-save is exactly right: OwnerId is a same-record field update, no related records or callouts needed. Uses `triggerType=RecordBeforeSave`. |
| 1. Trigger correctness | Entry conditions limit | 5 | 2 | `<recordTriggerType>CreateAndUpdate</recordTriggerType>` with no entry conditions — fires on every Lead save including updates that didn't touch Country or Lead_Score__c. Should add entry conditions: `ISCHANGED(Country) OR ISCHANGED(Lead_Score__c) OR ISNEW()`. |
| 1. Trigger correctness | Bypass logic present | 5 | 5 | `Check_Bypass` decision at flow top checks `$Permission.Bypass_Flow_Lead_Routing`. If true, flow exits immediately with no OwnerId change. Correct pattern. |
| 1. Trigger correctness | apiVersion ≥ 62.0 | 5 | 5 | `<apiVersion>62.0</apiVersion>` — satisfies the minimum. |
| 2. Bulk safety | No DML in loops | 5 | 5 | No loops in the flow at all. All assignments operate on `$Record` which is a single-record reference in before-save context. No DML elements present (before-save flows write via `$Record` assignment, not via explicit DML). |
| 2. Bulk safety | No Get Records in loops | 5 | 5 | All 5 `recordLookups` are outside any loop. The flow has zero loop elements. |
| 2. Bulk safety | Mental 251+ record test | 5 | 0 | FAILS. The flow has 5 `recordLookups` (one per queue). In a bulk insert/update of 251+ Leads, all 5 lookups fire per-record: 5 × 251 = 1,255 SOQL queries — way above the 100-per-transaction governor limit. The correct fix is to look up all 5 queues once before any record processing, or cache in a static resource / custom metadata. This is the single most serious architectural gap. |
| 2. Bulk safety | Transform used over loops | 5 | 5 | No loops in the flow; routing logic uses Decision branches on `$Record` fields directly. Transform is not applicable here — the scalar nature of the routing makes this a non-issue. Full points. |
| 3. Element design | Same-type grouping | 5 | 5 | All 5 `<assignments>` are consecutive. Both `<decisions>` are consecutive. All 5 `<recordLookups>` are consecutive. XML type order matches canonical order from CLAUDE.md: `assignments` → `decisions` → `description` → `environments` → `interviewLabel` → `label` → `processMetadataValues` → `processType` → `recordLookups` → `start` → `status` → `variables`. |
| 3. Element design | $Record direct | 5 | 5 | `$Record.OwnerId`, `$Record.Country`, `$Record.Lead_Score__c` are referenced directly throughout. No unnecessary variables wrapping `$Record`. Never looped. |
| 3. Element design | Two-step parent queries | 5 | 5 | All lookups are flat on the `Group` object (no parent traversal). No `Parent.Field` notation used anywhere. Rubric item is fully satisfied. |
| 3. Element design | No hardcoded IDs | 5 | 5 | All 5 queues are resolved by `DeveloperName` + `Type = Queue` filter on the `Group` object. No OwnerId strings or 18-character record IDs in the Flow. |
| 4. Error handling | Fault paths on DML/Get | 5 | 0 | All 5 `recordLookups` have no `<faultConnector>`. If any queue is missing (renamed, deleted, deactivated), the lookup silently returns null and `$Record.OwnerId` is set to null — Lead loses its owner with no error surface. Should add fault paths to each lookup routing to a logging assignment or re-throw. |
| 4. Error handling | Fault connectors to different element | 5 | 5 | No fault connectors exist to evaluate — but there are no self-referencing fault connectors either. Awarding 5 pts because the rubric item is about a specific fault-connector anti-pattern (self-reference), and there are no violations of it. If fault paths were present they would need to route elsewhere; they are simply absent (scored separately above). |
| 4. Error handling | Subflows no faultConnector | 5 | 5 | No `<subflows>` elements in the Flow. Rubric condition is satisfied by absence. |
| 5. Naming + activation | API name pattern | 5 | 5 | `Lead_BeforeSave_GeoScoreRouting` exactly matches `ObjectName_TriggerType_Description` convention defined in CLAUDE.md. |
| 5. Naming + activation | Human-readable label | 5 | 5 | `<label>Lead - Before Save - Geo Score Routing</label>` — clearly readable, includes object, trigger type, and purpose. |
| 5. Naming + activation | Draft-first deploy | 5 | 4 | Per project context the flow was deployed as Draft first, verified with 3 test Leads, then activated. The final committed file shows `<status>Active</status>` which is correct post-activation. Deducting 1 point because the Draft→Active lifecycle is not documented anywhere in the repo (no note in docs/ or commit history describing which commits were Draft vs Active deploys). |
| 6. Bypass + governance | Bypass perm honored | 5 | 5 | `Check_Bypass` → `Has_Bypass` rule reads `$Permission.Bypass_Flow_Lead_Routing` and routes to an implicit end (no connector on the outcome) if true, skipping all lookups and assignments. Correct implementation. |
| 6. Bypass + governance | Custom metadata for config | 5 | 0 | The score threshold (75) is hardcoded as `<numberValue>75.0</numberValue>` in two separate decision rules (NA_Senior and EMEA_Senior). Changing the threshold requires editing and redeploying the Flow. This should live in a `Lead_Routing_Config__mdt` custom metadata record. This is the second major gap — explicitly called out in the build gotchas. |
| 6. Bypass + governance | Description documents intent | 5 | 5 | `<description>` is thorough: explains routing logic (Country + Lead_Score__c), queue targets, bypass mechanism, and credits the CLAUDE.md project. Satisfies the rubric. |
| 6. Bypass + governance | Test scenarios documented | 5 | 3 | 3 test Leads were verified correct per the project context. However, there is no `docs/` test scenario file and the Flow `<description>` doesn't enumerate the specific test cases (e.g., "US + score 80 → Senior_AE_NA"). Deducting 2 points: the testing happened but wasn't persisted as documented scenarios for future regression. |
| **TOTAL** |  | **110** | **84** |  |

## Summary

- **Final score: 84/110**
- **Deployment gate (≥88): FAIL** — 4 points below gate. The Flow is deployed and working, but would not pass the pre-deploy gate if scored before deployment.
- **Lowest-scoring categories:**
  - Category 2 (Bulk safety): 15/20 — 5 SOQL lookups per record fails the 251+ governor limit test; each queue lookup needs to be moved outside the per-record execution or replaced with a custom metadata lookup.
  - Category 4 (Error handling): 10/15 — no fault paths on any of the 5 `recordLookups`; silent null-OwnerId failure is a production risk.
  - Category 6 (Bypass + governance): 13/20 — hardcoded score threshold (75.0) instead of custom metadata; test scenarios not persisted as docs.
- **Recommendations for V2:**
  1. **Custom metadata for thresholds**: Create `Lead_Routing_Config__mdt` with a `Score_Threshold__c` field. Replace the two hardcoded `75.0` numberValues with a `recordLookup` on the CMDT record. This also fixes Category 6 score.
  2. **Fault paths on all recordLookups**: Add fault connectors to each of the 5 queue lookups routing to a shared assignment element that logs the failure (e.g., sets a `Routing_Error__c` checkbox on the Lead) before the transaction completes.
  3. **Entry conditions**: Add `ISNEW() OR ISCHANGED(Country) OR ISCHANGED(Lead_Score__c)` to `<start>` entry conditions so the flow doesn't fire on every Lead update (e.g., updating phone number).
  4. **Bulk-safe queue resolution**: Replace the 5 per-record SOQL lookups with a single `recordLookups` collection fetch of all 5 queues filtered by Type=Queue and DeveloperName IN (...), then use assignment/decision to extract each queue's Id. Or use custom metadata to store queue DeveloperName → static mapping.
  5. **Permission set wrapper**: The `Lead_Score__c` custom field requires an explicit permission set to grant FLS to profiles other than System Administrator. Without it, production profiles will hit `INVALID_FIELD` on insert.
  6. **Test scenario doc**: Create `docs/test-scenarios.md` enumerating at minimum: NA+score≥75, NA+score<75, EMEA+score≥75, EMEA+score<75, APAC (unrouted), bypass permission active.
