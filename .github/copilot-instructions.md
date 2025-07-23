## General writing guidelines
- No need to add docstrings for functions that are self-explanatory.
- All user-facing error messages should be in Chinese.
- All internal docstrings, comments and error messages should be in English.
- Use Pathlib instead of os for file and directory operations.

## Frontend writing guidelines
- Generic CSS is integrated into the base.html template.
- When making API calls, only check for the HTTP status code for errors.
- Display error messages as they are returned from the API, no need to add more text.
- Use response.json().detail for error messages.
- Default to using async/await for API calls
- Use camel case for JavaScript, kebab case for html, snake case for Python and json

## API writing guidelines
- All endpoint functions should have suffix _api to avoid naming conflicts.
- Write request parameters as function parameters, NOT a request dataclass.
- When writing endpoints that require authentication, use Depends(require_session) from api/auth_api.py and get_current_user(session_id) from services/auth.py if needed.
- Handle exceptions in the API layer and return appropriate HTTP responses.
- When passing date/time values, use ISO 8601 format
- Data related functions should specify the indexing value in the function name e.g _by_id.
- Specify return type for functions if not obvious, e.g _as_dict, _as_safe_json.

## Services writing guidelines
- Define response dataclasses only if the response is not a simple success message or a single value
- Response dataclasses should not contain success and error messages since they are handled by Python exceptions
- Services should use get_, create_, delete_, update_ as prefixes for functions
- Any errors should be raised and handled in the API layer

## Dataclass writing guidelines
- Use Pydantic BaseModel for dataclasses
- Use BaseModels and Enums as types whenever possible.
- Write docstrings showing its fields and types for all dataclasses, do not add description for each field. Add a Fields: subheading.
- For enums, show its fields and values instead of type.

## Database writing guidelines
- Data retrieval functions should use read_, write_, erase_, overwrite_ as prefixes
- Database field name should not include prefixes like "cohort_" or "user_"
- But when passing data internally, do include these prefixes unless using a dataclass
- Problems such as values not found should be raised as exceptions, not returned as None
- Database writing functions should assign the id of the incoming dataclass as a side effect, while also returning the id.
- There's only one connection at a time, check _main_conn in database/database_conn.py before using it

## Data analysis writing guidelines
- Use df.at for single value, and [] for a row/column.

## Translated Terminology
届 - cohort
科目分数/总分统称 - score_type
总分（三科，四科等） - total
赋分 - normalized_score
原始分 - original_score
排名 - rank
班号 - class_id
班内学号 - student_number
5位学号 - full_student_number
年级 - grade_level
选科组合 - subject_combination
学生记录（会改变） - student_record
学生信息（不变） - person
统计数据 - statistics
区 - district
单科中英文缩写：语数英物历化生政地 - CMEFHKBPG （按读音第一个音素）
写选科组合字符串时按以上顺序