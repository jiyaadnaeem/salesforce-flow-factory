# LinkedIn Post Draft — Salesforce Flow Factory

## Hook
I asked Claude Code to build a lead routing Flow in Salesforce.
Here's what happened — and the 5 gotchas that would have broken it without my Admin knowledge.

## Slides outline (7-slide carousel)
1. Hook + metric (time saved vs Flow Builder clicks)
2. The CLAUDE.md (rubric + gotchas) — screenshot of `CLAUDE.md` section "110-point Flow rubric"
3. The natural-language ask vs the 47 clicks in Flow Builder — before/after
4. The 5 most damaging real gotchas hit during this build (see "Real gotchas" section below — these are the source of truth, NOT the hypothetical list in CLAUDE.md)
5. The deployed Flow on the canvas — screenshot from `salesforce-dev` org
6. The 3 test Leads landing in expected queues — query result screenshot
7. "Here's the repo" — link to `salesforce-flow-factory` GitHub repo

## Real gotchas hit during this build (use these in slide 4)

1. **`queueSortOrder` isn't a valid Queue metadata element.** The plan I wrote had it. Salesforce rejected the deploy until we removed it. Lesson: the only schema source of truth is the org's WSDL, not what feels right.

2. **`supportedObjects` is also not the right element name for Queue routing.** The actual schema element is `queueSobject` with a `sobjectType` child. The Salesforce documentation has confusing legacy aliases here.

3. **Queue element ordering matters: `doesSendEmailToMembers` must come before `name`.** Schema validation is strict — alphabetical-by-element-type ordering isn't enough; the API enforces a specific child sequence.

4. **`IsIn` operator doesn't work on plain text fields like `Lead.Country`.** My plan used `IsIn` with comma-separated country codes. The fix was to use multiple `EqualTo` conditions with `OR` `conditionLogic` — 12 condition blocks instead of 1, but actually correct.

5. **Flow recordLookups with `storeOutputAutomatically=false` need BOTH `<outputReference>` AND a matching `<variables>` SObject declaration.** Dry-run validates schema but doesn't catch missing variable definitions — the flow would have failed at runtime, assigning null OwnerIds, without any deploy-time signal.

## Honorable mention
- `Lead_Score__c` deployed cleanly but System Administrator didn't auto-get FLS on the custom field. Insert tests returned "INVALID_FIELD" until FLS was granted. The metadata schema for `CustomField` doesn't encode FLS — that lives in permission sets / profiles. Production-ready V2 needs a permission set wrapper.

## CTA / closing line
Salesforce Admins: the AI works when you tell it what your org looks like.
Generic prompts hallucinate. A CLAUDE.md with your conventions is the multiplier.

## Status
Draft. Publish after screenshots captured.
Target post day: Tuesday–Thursday, 8–9 AM ET.
Hashtags: #ClaudeCode #SalesforceAdmin #RevOps #GTMEngineering
