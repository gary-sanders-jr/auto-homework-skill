# Canvas API Notes

## Setup

Use an access token when possible. In Canvas this is commonly created from Account > Settings > Approved Integrations > New Access Token. Some institutions disable this; use the browser fallback in that case.

Environment variables:

```powershell
$env:CANVAS_BASE_URL = "https://canvas.example.edu"
$env:CANVAS_TOKEN = "paste-token-here"
```

Do not commit tokens, passwords, cookies, or downloaded private course material.

## Useful Endpoints

- `GET /api/v1/courses?enrollment_state=active`
- `GET /api/v1/courses/:course_id/assignments`
- `GET /api/v1/courses/:course_id/assignments/:assignment_id`
- `POST /api/v1/courses/:course_id/assignments/:assignment_id/submissions`

Canvas paginates many responses with the `Link` header. Follow `rel="next"` until no next link remains.

## Submission Types

The helper supports:

- `online_text_entry`: submit `submission[submission_type]=online_text_entry` and `submission[body]=...`
- `online_url`: submit `submission[submission_type]=online_url` and `submission[url]=...`

File upload is a multi-step Canvas flow implemented by `submit-file`:

1. Request an upload URL from the assignment submission files endpoint.
2. Upload the file to the returned URL with the returned form fields.
3. Submit with `submission[file_ids][]=...`.

The helper command is:

```bash
python scripts/canvas_helper.py submit-file --course-id 123 --assignment-id 456 --file final.pdf --confirm-submit
```

Repeat `--file` for multiple files. Do not run this command until the learner has reviewed the final file and explicitly confirmed submission.

## Practical Limits

Canvas API access may not cover LTI/external-tool assignments, quizzes, locked modules, peer reviews, Google Drive submissions, or school-specific plugins. For those, use the browser fallback and keep the user in control.
