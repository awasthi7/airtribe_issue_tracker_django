from django.shortcuts import render
import json
import os
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from issues.models import Reporter, Issue, CriticalIssue, LowPriorityIssue

REPORTERS_FILE = 'reporters.json'
ISSUES_FILE = 'issues.json'


def _read_json(filepath):
    if not os.path.exists(filepath):
        with open(filepath, 'w') as f:
            json.dump([], f)
        return []
    with open(filepath, 'r') as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return []


def _write_json(filepath, data):
    with open(filepath, 'w') as f:
        json.dump(data, f, indent=2)


@csrf_exempt
def reporters_view(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON payload'}, status=400)

        try:
            reporter = Reporter(
                id=data.get('id'),
                name=data.get('name', ''),
                email=data.get('email', ''),
                team=data.get('team', '')
            )
            reporter.validate()
        except ValueError as e:
            return JsonResponse({'error': str(e)}, status=400)

        reporters = _read_json(REPORTERS_FILE)

        # Prevent duplicate IDs
        if any(r['id'] == reporter.id for r in reporters):
            return JsonResponse({'error': f"Reporter with id {reporter.id} already exists"}, status=400)

        reporter_dict = reporter.to_dict()
        reporters.append(reporter_dict)
        _write_json(REPORTERS_FILE, reporters)

        return JsonResponse(reporter_dict, status=201)

    elif request.method == 'GET':
        reporters = _read_json(REPORTERS_FILE)
        reporter_id_param = request.GET.get('id')

        if reporter_id_param is not None:
            try:
                reporter_id = int(reporter_id_param)
            except ValueError:
                return JsonResponse({'error': 'Invalid ID format'}, status=400)

            for reporter in reporters:
                if reporter['id'] == reporter_id:
                    return JsonResponse(reporter, status=200)
            return JsonResponse({'error': 'Reporter not found'}, status=404)

        return JsonResponse(reporters, safe=False, status=200)

    return JsonResponse({'error': 'Method not allowed'}, status=405)


@csrf_exempt
def issues_view(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
        except json.JSONDecodeError:
            return JsonResponse({'error': 'Invalid JSON payload'}, status=400)

        priority = data.get('priority', '')
        kwargs = {
            'id': data.get('id'),
            'title': data.get('title', ''),
            'description': data.get('description', ''),
            'status': data.get('status', ''),
            'priority': priority,
            'reporter_id': data.get('reporter_id'),
        }

        if 'created_at' in data:
            kwargs['created_at'] = data['created_at']

        # Polymorphic instantiation based on priority
        if priority == 'critical':
            issue = CriticalIssue(**kwargs)
        elif priority == 'low':
            issue = LowPriorityIssue(**kwargs)
        else:
            issue = Issue(**kwargs)

        try:
            issue.validate()
        except ValueError as e:
            return JsonResponse({'error': str(e)}, status=400)

        # Verify reporter exists (1:many integrity check)
        reporters = _read_json(REPORTERS_FILE)
        if not any(r['id'] == issue.reporter_id for r in reporters):
            return JsonResponse({'error': 'Reporter not found'}, status=404)

        issues = _read_json(ISSUES_FILE)
        if any(i['id'] == issue.id for i in issues):
            return JsonResponse({'error': f"Issue with id {issue.id} already exists"}, status=400)

        issue_dict = issue.to_dict()
        issues.append(issue_dict)
        _write_json(ISSUES_FILE, issues)

        response_data = dict(issue_dict)
        response_data['message'] = issue.describe()
        return JsonResponse(response_data, status=201)

    elif request.method == 'GET':
        issues = _read_json(ISSUES_FILE)
        issue_id_param = request.GET.get('id')
        status_param = request.GET.get('status')

        # Filter by single ID
        if issue_id_param is not None:
            try:
                issue_id = int(issue_id_param)
            except ValueError:
                return JsonResponse({'error': 'Invalid ID format'}, status=400)

            for issue in issues:
                if issue['id'] == issue_id:
                    return JsonResponse(issue, status=200)
            return JsonResponse({'error': 'Issue not found'}, status=404)

        # Filter by status
        if status_param is not None:
            filtered_issues = [i for i in issues if i.get('status') == status_param]
            return JsonResponse(filtered_issues, safe=False, status=200)

        # Return all issues
        return JsonResponse(issues, safe=False, status=200)

    return JsonResponse({'error': 'Method not allowed'}, status=405)
# Create your views here.
