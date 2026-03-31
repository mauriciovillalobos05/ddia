# Simple In-Memory Key-Value Store

A lightweight Flask-based REST API designed as a proof-of-concept for data storage. This project serves as **Phase 1** of a multi-part series exploring distributed systems and transaction integrity.

## Overview

This server provides a simple interface to store and retrieve data using unique identifiers. It uses a Python dictionary as the primary data structure, offering $O(1)$ average time complexity for both reads and writes.

## API Reference

### Store a Value
`PUT /keys/<id>`

**Request Body:**
```json
{
  "value": "your_data_here"
}