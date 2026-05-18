# Test Scenarios — Lead_BeforeSave_GeoScoreRouting

Run these scenarios after any deploy that touches the Flow, the routing queues, or the `Lead_Routing_Config__mdt` threshold.

## Setup

- Threshold: 75 (from `Lead_Routing_Config__mdt.Default.Score_Threshold__c`)
- Running user must have `Flow_Factory_User` permission set (for FLS on Lead_Score__c, Routing_Error__c, Routing_Error_Message__c)

## Routing matrix

| LastName | Country | Lead_Score__c | Expected Owner.Name | Expected Owner.Type |
|---|---|---|---|---|
| FlowFactory_NA_Senior | US | 80 | Senior AE NA | Queue |
| FlowFactory_NA_SDR | US | 50 | SDR NA | Queue |
| FlowFactory_EMEA_Senior | United Kingdom | 90 | Senior AE EMEA | Queue |
| FlowFactory_EMEA_SDR | United Kingdom | 50 | SDR EMEA | Queue |
| FlowFactory_APAC | Japan | 90 | APAC Unrouted | Queue |

## Insert via MCP

```json
mcp__salesforce-admin__salesforce_dml_records:
{
  "operation": "insert",
  "objectName": "Lead",
  "records": [
    {"FirstName":"Test", "LastName":"FlowFactory_NA_Senior", "Company":"Test", "Country":"US", "Email":"ff1@example.com", "Lead_Score__c":80},
    {"FirstName":"Test", "LastName":"FlowFactory_NA_SDR", "Company":"Test", "Country":"US", "Email":"ff2@example.com", "Lead_Score__c":50},
    {"FirstName":"Test", "LastName":"FlowFactory_EMEA_Senior", "Company":"Test", "Country":"United Kingdom", "Email":"ff3@example.com", "Lead_Score__c":90},
    {"FirstName":"Test", "LastName":"FlowFactory_EMEA_SDR", "Company":"Test", "Country":"United Kingdom", "Email":"ff4@example.com", "Lead_Score__c":50},
    {"FirstName":"Test", "LastName":"FlowFactory_APAC", "Company":"Test", "Country":"Japan", "Email":"ff5@example.com", "Lead_Score__c":90}
  ]
}
```

## Assert via SOQL

```sql
SELECT LastName, Country, Lead_Score__c, Owner.Name, Owner.Type, Routing_Error__c, Routing_Error_Message__c
FROM Lead WHERE LastName LIKE 'FlowFactory_%' ORDER BY LastName
```

All rows must match the expected table above and `Routing_Error__c` must be false.

## Bypass test

Insert a Lead while logged in as a user assigned to `Flow_Factory_Bypass` permission set. The Lead's OwnerId should remain unchanged (the running user, or whatever was set manually). `Routing_Error__c` should be false. No routing should occur.

## Bulk safety test (251 Leads)

Insert 251 Leads in a single bulk DML call alternating Country/Score across all 5 routing branches. Distribution suggested:
- 50 NA Senior (US, score 85)
- 50 NA SDR (US, score 40)
- 50 EMEA Senior (Germany, score 80)
- 50 EMEA SDR (France, score 30)
- 51 APAC (Japan, score 70)

Use `sf data import bulk` with a CSV:

```bash
sf data import bulk --sobject Lead --file bulk_leads.csv --target-org salesforce-dev --wait 10 --line-ending LF
```

**Important:** CSV must use LF line endings, not CRLF. Salesforce bulk import rejects CRLF with `LineEnding is invalid` error.

Expected: all 251 saved successfully, 0 governor-limit errors, `COUNT(Routing_Error__c=true) = 0`, 5 distinct OwnerIds.

Verify with:

```sql
SELECT COUNT(Id) total, COUNT_DISTINCT(OwnerId) distinct_owners FROM Lead WHERE LastName LIKE 'BulkTest_%'
SELECT COUNT(Id) error_count FROM Lead WHERE LastName LIKE 'BulkTest_%' AND Routing_Error__c = true
```

Expected: `total = 251`, `distinct_owners = 5`, `error_count = 0`.

## Cleanup

```sql
SELECT Id FROM Lead WHERE LastName LIKE 'FlowFactory_%' OR LastName LIKE 'BulkTest_%'
```

Delete via `mcp__salesforce-admin__salesforce_dml_records` with `operation: "delete"` and the IDs returned, OR use `sf data delete bulk` with a CSV.
