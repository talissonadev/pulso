# 3. Messaging behind a port

Status: accepted · 2026-12-13

## Context

Clients are reached on WhatsApp, often in a group they share with the team. The official WhatsApp
Business Cloud API only sends approved templates to private chats; gateways such as the Evolution
API reach groups but are a different integration with different risks. Teams also need to develop
and test without sending anything.

## Decision

Dispatch depends on a one-method protocol, `Messenger.send(message) -> provider_id`. Three
adapters ship with Pulso:

- `ConsoleMessenger`, the default, prints messages with masked recipients.
- `EvolutionApiMessenger` sends text to numbers and groups through an Evolution API gateway.
- `WhatsAppCloudMessenger` fills an approved template with four parameters (client, period,
  project, link) and refuses group recipients.

`PULSO_MESSENGER` picks the adapter, and `build_messenger` checks that its settings exist before
anything is sent. Every adapter turns network and provider errors into `MessagingError`, so a
failed send leaves the request pending and the next dispatch retries it.

## Consequences

- Adding a provider is one small class and one branch in the factory.
- Tests use a fake messenger and HTTP mock transports; nothing is sent in CI.
- Using an unofficial gateway is an explicit choice made in configuration.
