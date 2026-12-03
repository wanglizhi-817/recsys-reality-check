# Security policy

RecSys logs may contain sensitive behavioral data. This project runs locally and does not upload data, call external APIs, or include telemetry.

## Safe use

- Hash or remove direct user identifiers before export.
- Use least-privilege access and short retention for audit extracts.
- Do not commit audit CSVs or generated artifacts containing real data.
- Review HTML artifacts before sharing; aggregate results can still reveal business-sensitive information.

## Reporting a vulnerability

Please use GitHub private vulnerability reporting for the repository. Do not open a public issue containing exploit details or private data.
