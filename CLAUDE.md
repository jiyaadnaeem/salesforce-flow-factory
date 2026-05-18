# Salesforce Flow Factory

A Claude Code project for generating, validating, and deploying Salesforce Flows reliably. Mirrors the proven CLAUDE.md pattern from the `salesforce-admin` workspace.

## Default org

- **Alias:** `salesforce-dev`
- **Username:** `jiyaadnaeemcpq@gmail.com`
- Verify at session start: `sf org display --target-org salesforce-dev`
- If a different org is needed, the user will say so explicitly.

## MCP tools available

- `salesforce-admin`: schema introspection (`salesforce_describe_object`), DML (`salesforce_dml_records`), Apex execution (`salesforce_execute_anonymous`), SOQL (`salesforce_query_records`).
- `salesforce-dx`: deployment (`deploy_metadata`), retrieval (`retrieve_metadata`), org list (`list_all_orgs`).

## Skills to auto-activate

- `sf-flow` (primary): for ALL Flow XML work. Apply the 110-point rubric below before deploying.
- `sf-deploy`: when a deploy fails or needs troubleshooting.
- `sf-metadata`: when an object/field/picklist needed by a Flow does not yet exist.
- `sf-data`: when seeding test records to verify Flow behavior.
- `sf-apex`: only when a Flow needs an invocable Apex action.

## Naming conventions

- Flow API name: `ObjectName_TriggerType_Description`
  - Examples: `Lead_BeforeSave_GeoScoreRouting`, `Opportunity_AfterSave_NotifyOwner`, `Account_Screen_GuidedTier`.
- Custom field: `PascalCase__c` (e.g. `Lead_Score__c`).
- Queue developer name: `PascalCase` (e.g. `Senior_AE_NA`).
- Custom permission for Flow bypass: `Bypass_Flow_<FlowName>`.

## 110-point Flow rubric (gate: ≥88 to deploy)

### 1. Trigger correctness — 20 pts

- Right Flow type: before-save for same-record field updates; after-save for related records, email, callouts; screen for guided UI; scheduled for batch. (5)
- Entry conditions limit when the Flow runs (don't fire on every update). (5)
- Bypass logic present: custom permission OR bypass field. (5)
- `<apiVersion>` ≥ 62.0. (5)

### 2. Bulk safety — 20 pts

- No DML inside loops. (5)
- No Get Records inside loops. (5)
- Mental test with 251+ records: would it hit governor limits? (5)
- DML/Get Records live on the decision branch that needs them, NOT before the decision. Only the executed path incurs the cost. (5)

### 3. Element design — 20 pts

- Same-type elements grouped consecutively; groups ordered alphabetically by type (see gotcha #5 for full type ordering). (5)
- `$Record` used directly in record-triggered flows — never looped. (5)
- Two-step pattern for parent relationships (no `Parent.Field` in `recordLookups`). (5)
- No hardcoded record IDs — always look up by `DeveloperName` / `Name`. (5)

### 4. Error handling — 15 pts

- Fault paths on every DML and Get Records that can fail. (5)
- Fault connectors route to a DIFFERENT element (never self-reference — deploys fail). (5)
- `<subflows>` does NOT have a `<faultConnector>` (handle inside the subflow). (5)

### 5. Naming + activation — 15 pts

- API name matches `ObjectName_TriggerType_Description`. (5)
- `<label>` is human-readable. (5)
- Deployed as `<status>Draft</status>` first if risk is non-trivial; activated after verification. (5)

### 6. Bypass + governance — 20 pts

- Bypass custom permission honored at top of flow. (5)
- Thresholds/IDs come from Custom Metadata, not magic numbers in Decisions. (5)
- `<description>` documents intent and business owner. (5)
- Test scenarios documented in `docs/` or in the Flow `<description>`. (5)

## 8 XML gotchas to avoid (enforced from sf-flow skill)

1. **Never** use `<storeOutputAutomatically>true</storeOutputAutomatically>` — it retrieves all fields (data leak). Always list `<queriedFields>` explicitly.
2. **No relationship traversal** in `recordLookups` — Flow XML cannot do `Parent.Field`. Use two lookups: get child by ID, then get parent by ID.
3. **`$Record` is a single record** in record-triggered flows. Never wrap it in a loop.
4. **Never combine** `<storeOutputAutomatically>` AND `<outputReference>` on the same element.
5. **Same-type element grouping** is mandatory: every `<assignments>` block must be consecutive, every `<decisions>` block must be consecutive, etc. Then groups themselves appear in alphabetical type order. Two `<assignments>` blocks separated by a `<decisions>` block will fail with a cryptic "Element X is duplicated at this location" error. Canonical type order: `assignments`, `constants`, `decisions`, `description`, `environments`, `formulas`, `interviewLabel`, `label`, `loops`, `processMetadataValues`, `processType`, `recordCreates`, `recordDeletes`, `recordLookups`, `recordUpdates`, `runInMode`, `screens`, `start`, `status`, `subflows`, `textTemplates`, `variables`, `waits`.
6. **Fault connectors must point to a different element** — never self-reference.
7. **`<subflows>` cannot have `<faultConnector>`** — handle faults inside the subflow.
8. **`<start>` must have a `<connector>`** to at least one element. Otherwise nothing runs.

## Deployment procedure (always this order)

1. **Dry-run**: `sf project deploy start --dry-run --source-dir force-app --target-org salesforce-dev`
2. **Deploy**: `sf project deploy start --source-dir force-app --target-org salesforce-dev`
3. **Activate** (if deployed as Draft): change `<status>` to `Active`, redeploy.
4. **Verify**: insert test record(s) via `mcp__salesforce-admin__salesforce_dml_records`, then query via `mcp__salesforce-admin__salesforce_query_records` to assert expected behavior.

## Sub-skill delegation triggers

- Object/field doesn't exist → invoke `sf-metadata` first to create it.
- Deploy error you can't resolve in one read → invoke `sf-deploy`.
- 251+ record bulk test → invoke `sf-data`.
- Invocable Apex action needed in Flow → invoke `sf-apex`.

## Safety rules

- **Never** modify an `Active` Flow without a dry-run first.
- **Never** hardcode an OwnerId / queue ID — always look up by `DeveloperName`.
- **Never** deploy a Flow without scoring ≥88 against the rubric above.
- **Never** delete a Flow in prod without snapshotting metadata first.
- **Never** place `Get Records` or DML before a Decision that determines whether it's needed. Push it onto the branch that needs it.

## Templates available

Reference patterns in `templates/` — adapt these when generating new Flows:

- `templates/before-save-field-calc.flow-meta.xml` — copy when the goal is "compute a field on the same record."
- `templates/after-save-email-alert.flow-meta.xml` — copy when the goal is "notify someone after a record changes."
- `templates/screen-flow.flow-meta.xml` — copy when the goal is "guide a user through a UI flow."
