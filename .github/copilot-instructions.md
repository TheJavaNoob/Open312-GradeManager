## Frontend writing guidelines
- Generic CSS is integrated into the base.html template.
- When making API calls, only check for the HTTP status code for errors.
- Display error messages as they are returned from the API, no need to add more text.
- Use response.json().detail for error messages.

## API writing guidelines
- All endpoint functions should have suffix _api to avoid naming conflicts.
- Define new request dataclasses in models/{module}_models.py. If not referenced as context, define them in the same file as the endpoint function and I will move them later.
- When writing endpoints that require authentication, use require_session from api/auth_api.py and get_current_user(session_id) from services/auth.py if needed.
- Handle exceptions in the API layer and return appropriate HTTP responses.
- When passing date/time values, use ISO 8601 format

## Services writing guidelines
- Define response dataclasses only if the response is not a simple success message or a single value
- Response dataclasses should not contain success and error messages since they are handled by Python exceptions
- Any errors should be raised and handled in the API layer

## Database writing guidelines
- Data retrieval functions should use read_ prefix rather than get_ 
- Database field name should not include prefixes like "cohort_" or "user_"
- But when passing data internally, do include these prefixes unless using a dataclass
