# AutoYT Studio - Logging and Error Handling

This document describes the comprehensive logging and error handling system implemented in AutoYT Studio.

## Overview

The logging system provides structured logging with different levels, file rotation, and comprehensive error handling across all components of the application.

## Configuration

### Environment Variables

```bash
# Logging configuration
LOG_LEVEL=INFO                    # DEBUG, INFO, WARNING, ERROR
LOG_FILE=autoyt.log              # Log file path
LOG_MAX_SIZE=10485760            # 10MB max file size
LOG_BACKUP_COUNT=5               # Number of backup files

# Worker configuration
WORKER_POLL_SEC=3.0              # Worker polling interval

# Research configuration
MAX_SOURCES=5                    # Maximum sources per research task
SEARCH_TIMEOUT=20                # Search timeout in seconds
HARD_DEADLINE_S=60               # Hard deadline for research tasks
```

### Log Levels

- **DEBUG**: Detailed information for debugging
- **INFO**: General information about application flow
- **WARNING**: Warning messages for potential issues
- **ERROR**: Error messages for actual problems

## Logging Features

### 1. Structured Logging

All log messages include:
- Timestamp
- Log level
- Module name and line number
- Descriptive message

Example:
```
2024-01-15 10:30:45 INFO [autoyt.routes.projects:25] Creating project with topic: 'How black holes form'
```

### 2. File Rotation

Logs are automatically rotated when they reach the configured size limit:
- `autoyt.log` - Current log file
- `autoyt.log.1` - Previous log file
- `autoyt.log.2` - Older log file
- etc.

### 3. Console and File Output

Logs are written to both:
- Console (for development)
- File (for production)

## Error Handling

### 1. Custom Exception Classes

```python
from autoyt.utils import AutoYTError, TaskError, ResearchError, SearchError

# Base exception
raise AutoYTError("Something went wrong", "ERROR_CODE", {"details": "..."})

# Specific exceptions
raise TaskError("Task processing failed")
raise ResearchError("Research operation failed")
raise SearchError("Search operation failed")
```

### 2. Database Session Management

```python
from autoyt.utils import db_session

with db_session() as session:
    # Database operations
    # Automatic commit on success, rollback on error
```

### 3. Route Error Handling

All route handlers use the `@handle_errors` decorator:

```python
from autoyt.utils import handle_errors

@bp.post("")
@handle_errors
def create_project():
    # Route logic
    # Automatic error handling and logging
```

## Logging Utilities

### 1. Task Progress Logging

```python
from autoyt.utils import log_task_progress

log_task_progress(
    task_id="task-123",
    project_id="project-456", 
    kind="RESEARCH",
    status="RUNNING",
    message="Task execution started"
)
```

### 2. Research Activity Logging

```python
from autoyt.utils import log_research_activity

log_research_activity(
    project_id="project-456",
    task_id="task-123",
    activity="searching",
    details="Query: black holes"
)
```

### 3. Search Provider Logging

```python
from autoyt.utils import log_search_provider_activity

log_search_provider_activity(
    provider="wikipedia",
    query="black holes",
    results_count=5
)
```

### 4. URL Fetch Logging

```python
from autoyt.utils import log_url_fetch_activity

log_url_fetch_activity(
    url="https://example.com",
    success=True,
    content_length=1024
)
```

## Component-Specific Logging

### 1. Flask Routes

All route handlers log:
- Request information (method, path, IP)
- Operation start/completion
- Error conditions
- Database operations

### 2. Worker Process

The worker logs:
- Startup and shutdown
- Task claiming and execution
- Task status changes
- Error conditions
- Configuration information

### 3. Research Agent

The research agent logs:
- Task start/completion
- Search operations
- URL fetching results
- Content extraction
- Fact extraction
- Error conditions

### 4. Search Providers

Search providers log:
- Search queries
- Provider selection
- Result counts
- Error conditions
- Fallback attempts

## Testing the Logging System

Run the test script to verify logging:

```bash
python test_logging.py
```

This will generate sample log entries to verify the system is working.

## Monitoring and Debugging

### 1. Real-time Log Monitoring

```bash
# Follow logs in real-time
tail -f autoyt.log

# Filter by log level
grep "ERROR" autoyt.log

# Filter by component
grep "autoyt.agents.researcher" autoyt.log
```

### 2. Log Analysis

```bash
# Count errors
grep -c "ERROR" autoyt.log

# Find failed tasks
grep "Task.*failed" autoyt.log

# Search for specific projects
grep "project-123" autoyt.log
```

### 3. Performance Monitoring

Logs include timing information for:
- Task execution duration
- URL fetch times
- Search operation times
- Database operation times

## Best Practices

### 1. Log Level Usage

- **DEBUG**: Detailed debugging information
- **INFO**: General application flow
- **WARNING**: Potential issues that don't stop execution
- **ERROR**: Actual errors that need attention

### 2. Error Handling

- Always use try/catch blocks
- Log errors with context
- Use appropriate exception types
- Provide meaningful error messages

### 3. Performance

- Avoid logging in tight loops
- Use DEBUG level for verbose logging
- Consider log rotation settings
- Monitor log file sizes

## Troubleshooting

### Common Issues

1. **Log file not created**: Check file permissions and directory existence
2. **No console output**: Verify LOG_LEVEL is not set too high
3. **Large log files**: Adjust LOG_MAX_SIZE and LOG_BACKUP_COUNT
4. **Missing logs**: Check if logging is properly initialized

### Debug Mode

For development, set:
```bash
export LOG_LEVEL=DEBUG
export FLASK_ENV=development
```

This will provide detailed logging for debugging.
