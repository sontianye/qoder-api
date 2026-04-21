# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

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
