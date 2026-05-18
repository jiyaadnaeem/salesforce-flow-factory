# Deployment Procedure

Project: `salesforce-flow-factory`
Target org: `salesforce-dev` (alias)

## Initial deploy (full project from scratch)

```bash
cd "/Users/jiyaadnaeem/Documents/Agent Workflows/salesforce-flow-factory"
sf project deploy start --dry-run --source-dir force-app --target-org salesforce-dev
sf project deploy start --source-dir force-app --target-org salesforce-dev
```

## Updating the Flow

The Flow lifecycle is always Draft → Active → Verify, never direct-to-Active.

```bash
# 1. Edit the Flow XML — leave status as Draft if it's currently Active
# 2. Dry-run
sf project deploy start --dry-run --source-dir force-app/main/default/flows --target-org salesforce-dev
# 3. Real deploy (still as Draft)
sf project deploy start --source-dir force-app/main/default/flows --target-org salesforce-dev
# 4. Verify with test Leads — see docs/test-scenarios.md
# 5. Edit Flow XML to change <status>Draft</status> to <status>Active</status>
# 6. Redeploy to activate
sf project deploy start --source-dir force-app/main/default/flows --target-org salesforce-dev
```

**Note (V2 build learning):** A Draft Flow does NOT fire on record save, so the literal "verify before activate" step requires either an Apex test or activating to Draft → activating to Active. In `salesforce-dev` (dev org, low risk), we activate immediately and verify with test Leads. For production deploys, use a sandbox to verify before promoting.

## Updating supporting metadata

The CMDT object + record cannot be deployed in the same call in this org — split into two:

```bash
# Deploy the CMDT object/field first
sf project deploy start --source-dir force-app/main/default/objects/Lead_Routing_Config__mdt --target-org salesforce-dev
# Then deploy the CMDT seed record(s)
sf project deploy start --source-dir force-app/main/default/customMetadata --target-org salesforce-dev
```

## Permission set assignment

After deploy, assign the relevant permission set to users:

```bash
# Grants FLS on Lead_Score__c, Routing_Error__c, Routing_Error_Message__c
sf org assign permset --name Flow_Factory_User --target-org salesforce-dev

# Grants the Bypass_Flow_Lead_Routing custom permission — for integration users, data loaders, admins
sf org assign permset --name Flow_Factory_Bypass --target-org salesforce-dev --on-behalf-of <username>
```

## Custom Metadata threshold updates

The Lead score threshold (currently 75) lives in `Lead_Routing_Config__mdt.Default`. To change it without redeploying the Flow:

1. Edit `force-app/main/default/customMetadata/Lead_Routing_Config.Default.md-meta.xml` — change the `<value>75</value>` line
2. Deploy just the custom metadata:
   ```bash
   sf project deploy start --source-dir force-app/main/default/customMetadata --target-org salesforce-dev
   ```
3. No Flow redeploy needed — the Flow reads the value at runtime via `Get_Score_Threshold`.

## Rollback

If a Flow update breaks routing in production:

```bash
# Revert to the previous git commit
git revert <bad-commit-sha>
# Deploy the reverted Flow
sf project deploy start --source-dir force-app/main/default/flows --target-org <prod-alias>
```

Salesforce automatically retains the previous active Flow version — the deploy will create a new version superseding it. You can also use Setup → Flows to manually activate an earlier version.

## CMDT seed record gotcha

When creating a new CMDT seed record file (`.md-meta.xml` under `customMetadata/`), the root `<CustomMetadata>` element must declare BOTH `xmlns:xsi` AND `xmlns:xsd` namespaces:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<CustomMetadata xmlns="http://soap.sforce.com/2006/04/metadata"
                xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
                xmlns:xsd="http://www.w3.org/2001/XMLSchema">
    ...
    <values>
        <field>Score_Threshold__c</field>
        <value xsi:type="xsd:double">75</value>
    </values>
</CustomMetadata>
```

Omitting `xmlns:xsd` causes `UNKNOWN_EXCEPTION` with zero useful error detail.
