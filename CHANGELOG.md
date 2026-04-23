# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- **BREAKING**: Migrated from text prompt injection to native stream-json architecture
- **BREAKING**: Replaced XML tool calling with native `type="function"` parsing
- **BREAKING**: Removed `prompt_builder.py`, `tool_injector.py`, `tool_parser.py` services
- qodercli now uses stdin NDJSON input instead of `-p` flag
- Updated state machine to handle native function items directly

### Added

- Security controls: `--disallowed-tools`, `--max-turns` flags
- Concurrency limiting with `asyncio.Semaphore` (default: 10 concurrent requests)
- `stream_json_builder.py` service for NDJSON message construction
- `function_parser.py` service for native function call parsing
- `concurrency.py` service for request throttling
- Feature flags: `ENABLE_IMAGES`, `ENABLE_NATIVE_TOOLS`
- New configuration options: `DISALLOWED_TOOLS`, `MAX_TURNS`, `MAX_CONCURRENT_REQUESTS`
- Comprehensive test coverage (47 tests, including 18 new tests)

### Fixed

- Conversation history bug where result lines incorrectly cleared assistant function calls
- Removed fragile XML regex parsing in favor of native function handling
- Improved error handling for malformed function JSON

## [0.1.0] - 2026-04-21

### Added

- Anthropic-compatible Messages API proxy via `qodercli`
- Model name mapping (Claude models -> Qoder tiers)
- Prompt builder with conversation history trimming
- Tool injection for structured tool calling
- Tool parser with XML tag boundary detection
- Streaming SSE response support
- Non-streaming JSON response support
- Token count stub endpoint
- Docker and docker-compose deployment
- Comprehensive test suite (46 tests)
