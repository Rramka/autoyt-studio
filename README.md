# AutoYT Studio — Sprint 1 P-01 Bootstrap

This is a minimal Flask app to satisfy P-01:
- POST `/projects` creates a project with `status=QUEUED`
- GET `/projects` lists projects
- GET `/` shows a simple UI to create and view projects
- GET `/events` exposes a Server-Sent Events stream. A `project_created` event is sent after creation.

## Features

- **Task-based workflow** with dependency management
- **Research agent** for automated content gathering
- **Real-time updates** via Server-Sent Events
- **Comprehensive logging** and error handling
- **Multiple search providers** with fallback mechanisms
- **Background worker** for task processing

## Quickstart

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python run.py  # or: flask --app wsgi:app run --debug
```

## P-03 Research Agent
Start the worker in a second terminal to process QUEUED tasks (RESEARCH first):

```bash
source .venv/bin/activate
python scripts/worker.py
```

## Logging and Error Handling

The application includes a comprehensive logging and error handling system:

- **Structured logging** with different levels (DEBUG, INFO, WARNING, ERROR)
- **File rotation** to manage log file sizes
- **Custom exception classes** for different error types
- **Database session management** with automatic rollback
- **Route error handling** with decorators

### Configuration

Set environment variables to configure logging:

```bash
export LOG_LEVEL=INFO                    # DEBUG, INFO, WARNING, ERROR
export LOG_FILE=autoyt.log              # Log file path
export LOG_MAX_SIZE=10485760            # 10MB max file size
export LOG_BACKUP_COUNT=5               # Number of backup files
```

### Monitoring

Monitor logs in real-time:

```bash
tail -f autoyt.log
```

For detailed documentation, see [LOGGING.md](LOGGING.md).
