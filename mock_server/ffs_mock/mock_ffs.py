"""Local FFS mock for benchmarks. Never forwards: no request leaves this machine (FFS sends real OTPs and
creates real bookings, so tests use this mock only; user rule 2026-11-24).

Built on the local backend.Backend (copied from the product's provider tests), adjusted
to the benchmark farmer in data/combined_20261123/ffs_sessions_en.json:
  - Farmer ID 99000000001, Gujarat (LGD 24), OTP 246810, village Langhnaj, survey numbers 101 and 102.
  - Entitlement 7 bags urea (group 11), 2 bags DAP (group 12); three named shops.
Failure cases (taken from real bh-dev FFS sessions):
  - login for Farmer ID 99000000009, or any state other than Gujarat -> provider error (farmer not found);
  - any OTP other than 246810 -> provider rejects it;
  - a booking at "Shree Pramukh Agro Center" (retailer 0) -> provider booking error (stock changed).

New synthetic identities 99000000101–106 select the November 26 regression scenarios.
Run: python <this file> [port]   (default port 17920; no product checkout required)
Every decoded request is appended to calls.jsonl next to this file.
"""
import json
import base64
import os
import sys
import time
from pathlib import Path

import httpx  # noqa: E402
import uvicorn  # noqa: E402
from fastapi import FastAPI, Request  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402

if __package__:
    from .backend import Backend, decode_body
else:
    from backend import Backend, decode_body

HERE = Path(__file__).resolve().parent
FARMER, STATE, OTP = '99000000001', 24, '246810'
UNREGISTERED = {'99000000009'}
SHOPS = ['Shree Pramukh Agro Center', 'Aarti Agro and Seeds', 'Aadhya Agro Agency', 'Patel Krishi Kendra',
         'Mehsana Fertilizer Depot', 'Gujarat Agro Inputs', 'Kisan Seva Kendra', 'Unjha Agro Traders']
FAILING_SHOP = 0
PROFILES = {'99000000101': 'mixed_stock', '99000000102': 'identity_first',
            '99000000103': 'identity_replacement', '99000000104': 'ambiguous_shops',
            '99000000105': 'missing_tehsil', '99000000106': 'long_reference'}
LONG_REFERENCE = 'TEST-24-11-2026-5550001-A1B2C3D4'

backend = Backend()
backend.expected_otp = OTP
backend.token_lifetime = 3600
for i, land in enumerate(backend.land):
    land.update(stateLgdCode=STATE, districtLgdCode=468, subDistrictLgdCode=3719, villageLgdCode=518001,
                villageName='Langhnaj', surveyNumber=str(101 + i), subSurveyNumber='')
backend.crops = [{'cropCode': '0101100', 'cropName': 'ડાંગર (Rice)'}, {'cropCode': '0501100', 'cropName': 'કપાસ (Cotton)'},
                 {'cropCode': '0401100', 'cropName': 'મગફળી (Groundnut)'}, {'cropCode': '0101900', 'cropName': 'ઘઉં (Wheat)'},
                 {'cropCode': '0101000', 'cropName': 'મકાઈ (Maize)'}]
backend.gfr = [{'gfrType': 1, 'recommendations': [
    {'productGroupId': 11, 'offeredBags': 7, 'noOfBagsRequired': 7, 'kgPerBag': 45, 'alreadyPurchasedBags': 0},
    {'productGroupId': 12, 'offeredBags': 2, 'noOfBagsRequired': 2, 'kgPerBag': 50, 'alreadyPurchasedBags': 0}]}]

app = FastAPI()
backends, pending, tokens = {}, {}, {}


def retailer(number, name, dap=10):
    return {'retailerId': number, 'retailerName': name, 'availableProducts': [
        {'products': [{'productId': 1089, 'noBagsAvailable': 10}]},
        {'products': [{'productId': 1005, 'noBagsAvailable': dap}]}]}


def shop_page(profile, body):
    level = body['territoryLevel']
    if profile == 'ambiguous_shops':
        shops = [retailer(200, 'MGC Rampur'), retailer(201, 'LSCS Rampur'), retailer(202, 'Test Agro Depot')]
    elif level == 'V':
        shops = [retailer(100 + i, f'Local Test Shop {i + 1}', dap=0) for i in range(6)]
    elif level == 'T':
        shops = []
    else:
        shops = [retailer(300, 'District Full Order Supplier')]
    page, size = int(body.get('pageNo', 1)), int(body.get('pageSize', 3))
    assert page > 0 and size > 0
    return dict(code=200, status='success', data=shops[(page - 1) * size:page * size],
                totalPages=(len(shops) + size - 1) // size, totalRecords=len(shops))


def log(entry):
    with Path(os.environ.get('FFS_MOCK_LOG', str(HERE / 'calls.jsonl'))).open('a') as f:
        f.write(json.dumps(entry, ensure_ascii=False) + '\n')


@app.get('/health')
async def health():
    return {'mock': True, 'forwards': False, 'calls': sum(len(b.calls) for b in backends.values()), 'profiles': PROFILES}


@app.api_route('/{path:path}', methods=['GET', 'POST'])
async def handle(path: str, request: Request):
    body = await request.body()
    req = httpx.Request(request.method, 'http://ffs.mock/' + path, headers=dict(request.headers), content=body,
                        params=dict(request.query_params))
    try:
        from copy import deepcopy
        decoded = decode_body(req)
        session = request.headers.get('x-session-id', 'direct-test')
        is_login = path.endswith('/loginByFarmerId')
        is_verify = path.endswith('/validateLoginByFarmerId')
        if is_login or is_verify:
            farmer = decoded['userFarmerId']
            if farmer in UNREGISTERED or str(decoded.get('userStateLgdCode')) != str(STATE):
                return JSONResponse({'code': 400, 'message': 'Farmer not found for this Farmer ID and state'}, status_code=400)
            if is_login:
                pending[session] = farmer
            elif pending.get(session) != farmer:
                return JSONResponse({'code': 400, 'message': 'No OTP pending for this Farmer ID'}, status_code=400)
        else:
            owner = tokens.get(request.headers.get('authorization', '').removeprefix('Bearer '))
            if not owner or owner[0] != session or pending.get(session) != owner[1]:
                return JSONResponse({'code': 401, 'message': 'Verified login required for this session and Farmer ID'}, status_code=401)
            farmer = owner[1]
        key = session, farmer
        if key not in backends:
            backends[key] = deepcopy(backend)
            backends[key].expected_otp = '135790' if farmer == '99000000103' else OTP
        selected = backends[key]
        profile = PROFILES.get(farmer, 'legacy')
        booking = path.endswith('createMultipleBookingV2')
        rid = decoded['bookingRequest'][0]['retailerId'] if booking else None
        dap = booking and any(p['productId'] == 1005 for p in decoded['bookingRequest'][0]['productLines'])
        stock_failure = rid == FAILING_SHOP or (profile in ('mixed_stock', 'missing_tehsil') and dap and 100 <= rid < 106)
        if booking and stock_failure:
            # Keep the complete provider payload validation even on the rejection path.
            selected.booking_error = {'code': 200, 'status': 'success', 'data': {
                'isValid': False, 'message': 'DAP unavailable; choose another retailer' if dap else 'Requested quantity is no longer available',
                'bookingResults': [{'retailerId': rid, 'isValid': False, 'statusCode': 409,
                                    'message': 'Stock changed; choose another retailer'}],
                'totalBookingsRequested': 1, 'totalBookingsSuccessful': 0, 'totalBookingsFailed': 1}}
        else:
            selected.booking_error = None
        response = await selected.respond(req)
        data = response.json()
        if is_verify and response.status_code == 200:
            user = data['data']
            claims = {'exp': time.time() + 3600, 'session': session, 'farmer': farmer}
            token = 'test.' + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=') + '.signature'
            user.update(userToken=token, userFarmerId=farmer, userStateLGDCode=STATE,
                        userId=41 + int(farmer[-3:]))
            tokens[token] = key
        if path.endswith('getRetailersByProductAvailabilityV4') and profile in ('mixed_stock', 'missing_tehsil', 'ambiguous_shops'):
            data = shop_page(profile, decoded)
        elif path.endswith('getRetailersByProductAvailabilityV4') and isinstance(data.get('data'), list):
            for shop in data['data']:
                shop['retailerName'] = SHOPS[shop['retailerId'] % len(SHOPS)]
                shop['address1'] = 'Langhnaj, Mehsana'
        if path.endswith('createMultipleBookingV2') and isinstance(data.get('data'), dict):
            # The test backend's fixed expiry is in the past; a booking expires two days from now.
            expiry = time.strftime('%Y-%m-%d 23:00:00', time.localtime(time.time() + 2 * 86400))
            for booking in data['data'].get('bookingResults') or []:
                if booking.get('isValid'):
                    booking['expiryDatetime'] = expiry
                    if profile == 'long_reference':
                        booking['procurementApplicationCode'] = LONG_REFERENCE
        log(dict(time=time.time(), path='/' + path, status=response.status_code, request=decoded))
        return JSONResponse(data, status_code=response.status_code)
    except Exception as exc:  # noqa: BLE001 - a broken mock must be visible, never silently succeed
        log(dict(time=time.time(), path='/' + path, error=repr(exc)))
        return JSONResponse({'code': 500, 'message': f'mock error: {exc}'}, status_code=500)


if __name__ == '__main__':
    uvicorn.run(app, host='127.0.0.1', port=int(sys.argv[1]) if len(sys.argv) > 1 else 17920, log_level='warning')
