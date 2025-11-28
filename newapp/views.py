from django.shortcuts import render
from .models import Airport, Route
from django.http import JsonResponse
from django.views.decorators.http import require_GET, require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from django.middleware.csrf import get_token
import json
from django.http import HttpResponseBadRequest
from django.db import IntegrityError

# Create your views here.

def home(request):

    Airport.objects.get_or_create(airport_code='CNN')

    
    airports = Airport.objects.order_by('airport_code')  # or 'airport_code'

    # compute shortest/longest by duration and pass them to the template
    routes_qs = Route.objects.all()
    shortest = None
    longest = None
    if routes_qs.exists():
        shortest = routes_qs.order_by('duration').first()
        longest = routes_qs.order_by('-duration').first()

    return render(request, "home.html", {"airports": airports, "shortest": shortest, "longest": longest})



@require_GET
def positions_by_airport(request):
    airport_id = request.GET.get("airport_id")

    # Basic validation: airport_id is required
    if not airport_id:
        return JsonResponse({"error": "Missing airport_id"}, status=400)

    try:
        airport = Airport.objects.get(pk=airport_id)
    except (Airport.DoesNotExist, ValueError):
        return JsonResponse({"positions": []}, status=404)

    routes_qs = Route.objects.filter(source_airport_code=airport)

    if routes_qs.exists():
        # If LEFT is already used, only RIGHT is available
        if routes_qs.filter(position__iexact="LEFT").exists():
            positions = [{"id": 2, "label": "RIGHT"}]
        else:
            positions = [{"id": 1, "label": "LEFT"}]
    else:
        #both positions are available
        positions = [{"id": 1, "label": "LEFT"}, {"id": 2, "label": "RIGHT"}]

    return JsonResponse({"positions": list(positions)})



@require_POST
def create_route(request):

    if request.content_type and 'application/json' in request.content_type:
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except json.JSONDecodeError:
            return HttpResponseBadRequest('Invalid JSON')
    else:
        payload = request.POST

    # from_loc may be a numeric airport id (from select) or absent.
    # We also accept from_airport_code (code string) to create or look up the airport.
    from_loc = payload.get('from_loc')
    from_airport_code = payload.get('from_airport_code')
    to_loc = payload.get('to_loc')
    to_airport_code = payload.get('to_airport_code') or (to_loc if to_loc else None)
    to_airport_id = payload.get('to_airport_id')
    position = payload.get('position')
    distance = payload.get('distance') or payload.get('duration') or 0

    # require: from_loc, position and some destination (to_loc text, to_airport_id or to_airport_code)
    if not (from_loc and position and (to_loc or to_airport_id or to_airport_code)):
        return JsonResponse({'error': 'Missing required fields'}, status=400)

    # map numeric position to label if needed
    if str(position) in ('1', '1'):
        position_label = 'LEFT'
    elif str(position) in ('2', '2'):
        position_label = 'RIGHT'
    else:
        position_label = position

    airport = None
    # If a numeric ID was provided, try to use the existing airport
    if from_loc:
        try:
            airport = Airport.objects.get(pk=int(from_loc))
        except (Airport.DoesNotExist, ValueError, TypeError):
            airport = None

    # If still not found but a code is provided, create or get by code
    if not airport and from_airport_code:
        airport, _created = Airport.objects.get_or_create(airport_code=from_airport_code)

    if not airport:
        return JsonResponse({'error': 'Invalid source airport'}, status=400)

    try:
        duration_val = float(distance)
    except (ValueError, TypeError):
        duration_val = 0.0

    # New requirement: if destination airport already exists in Airport table, don't save the route and return an error.
    dest_airport = None
    # If explicit id provided, check whether it exists — if it does, we must reject per requirement
    if to_airport_id:
        try:
            # If airport with this id exists, do not allow creating the route
            existing = Airport.objects.get(pk=int(to_airport_id))
            return JsonResponse({'error': 'destination airport already exists', 'existing_airport': {'id': existing.id, 'airport_code': existing.airport_code}}, status=409)
        except (Airport.DoesNotExist, ValueError, TypeError):
            return JsonResponse({'error': 'Invalid destination airport id'}, status=400)

    # If to_loc looks like an integer and matches an existing Airport id, treat that as 'exists' and reject
    if to_loc and str(to_loc).isdigit():
        try:
            existing = Airport.objects.get(pk=int(to_loc))
            return JsonResponse({'error': 'destination airport already exists', 'existing_airport': {'id': existing.id, 'airport_code': existing.airport_code}}, status=409)
        except (Airport.DoesNotExist, ValueError, TypeError):
            dest_airport = None

    # otherwise treat text/code; if code already exists, reject; if it does not exist, create it
    if to_airport_code:
        code = str(to_airport_code).strip().upper()
        existing_qs = Airport.objects.filter(airport_code__iexact=code)
        if existing_qs.exists():
            existing = existing_qs.first()
            return JsonResponse({'error': 'destination airport already exists', 'existing_airport': {'id': existing.id, 'airport_code': existing.airport_code}}, status=409)
        # create the destination airport since it doesn't already exist
        dest_airport = Airport.objects.create(airport_code=code)

    destination_code_str = dest_airport.airport_code if dest_airport else str(to_loc)

    route = Route.objects.create(
        source_airport_code=airport,
        destination_airport_code=destination_code_str,
        position=position_label,
        duration=duration_val,
    )

    return JsonResponse({'status': 'ok', 'route_id': route.id}, status=201)


@require_POST
def create_airport(request):
    
    if request.content_type and 'application/json' in request.content_type:
        try:
            payload = json.loads(request.body.decode('utf-8'))
        except json.JSONDecodeError:
            return HttpResponseBadRequest('Invalid JSON')
    else:
        payload = request.POST

    code = payload.get('airport_code')
    if not code:
        return JsonResponse({'error': 'airport_code is required'}, status=400)

    code = str(code).strip().upper()
    try:
        airport, created = Airport.objects.get_or_create(airport_code=code)
    except IntegrityError:
        # race condition: code already taken during create
        return JsonResponse({'error': 'airport code already exists'}, status=409)

    if created:
        return JsonResponse({'status': 'created', 'id': airport.id, 'airport_code': airport.airport_code}, status=201)
    else:
        # Already exists
        return JsonResponse({'error': 'airport code already exists', 'id': airport.id}, status=409)


@require_GET
def find_position(request):
    
    airport_id = request.GET.get('airport_id')
    side = request.GET.get('side')
    index = request.GET.get('index')

    if not (airport_id and side and index):
        return JsonResponse({'error': 'Missing parameters'}, status=400)

    try:
        airport = Airport.objects.get(pk=int(airport_id))
    except (Airport.DoesNotExist, ValueError, TypeError):
        return JsonResponse({'error': 'Invalid airport_id'}, status=400)

    try:
        idx = int(index)
        if idx < 1:
            raise ValueError()
    except ValueError:
        return JsonResponse({'error': 'Invalid index'}, status=400)
    
    ap = airport
    dr = 0

    for i in range(idx):
        rt = Route.objects.filter(source_airport_code=ap, position__iexact=side)
        if not rt.exists():
            return JsonResponse({'error': 'Not found'}, status=404)
        dr = dr+rt.first().duration
        ap = Airport.objects.filter(airport_code=rt.first().destination_airport_code).first()

    
    return JsonResponse({'route_id': 1, 'destination': ap.airport_code, 'position': side, 'duration': dr})