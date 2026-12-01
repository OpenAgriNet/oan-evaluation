"""Provider-contract checks over ASGI: no network, OTP delivery or real booking."""
import base64
import json
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
import httpx

from mock_server.ffs_mock import mock_ffs
from mock_server.ffs_mock.backend import IV, KEY, USER_PATH


def booking_payload(user_id=42, shop=1, dap=False):
    lines=[dict(productGroupId=11, productId=1089, plantId=99, isLooseBuy=False,
                noBagsRequested=2, quantityOfBagKg=45, totalQuantityKgRequested=90)]
    if dap:
        lines.append(dict(productGroupId=12, productId=1005, plantId=99, isLooseBuy=False,
                          noBagsRequested=1, quantityOfBagKg=50, totalQuantityKgRequested=50))
    return dict(seasonId=2, year=2026, month=12, requestedDatetime='2026-12-01 10:00:00',
        applicantUserId=user_id, contactNoForCommunication='9876543210', isReceiverApplicantSame=True,
        receiverUserId=user_id, receiverName='Mock Farmer', receiverMobileNo='9876543210',
        receiverAadharHash='test-hash', stateLgdCode=24, districtLgdCode=468,
        subDistrictLgdCode=3719, villageLgdCode=518001,
        selectedLandIds=[dict(farmLandOwnershipId='201', cropCode='0101100', farmLandPlotRegistryId='101')],
        bookingRequest=[dict(retailerId=shop, productLines=lines)],
        GFRRecommendation=[], gfrType=1, isProceedWithGfr=True)


class FfsMockTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        mock_ffs.backends.clear(); mock_ffs.pending.clear(); mock_ffs.tokens.clear()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=mock_ffs.app),
                                       base_url='http://fixture', headers={'X-Session-Id':'test-session'})
        patch.object(mock_ffs, 'log').start()

    async def asyncTearDown(self):
        await self.client.aclose()
        patch.stopall()

    async def user_request(self, suffix, payload):
        padder = padding.PKCS7(128).padder()
        raw = padder.update(json.dumps(payload).encode()) + padder.finalize()
        cipher = Cipher(algorithms.AES(KEY.encode()), modes.CBC(IV.encode())).encryptor()
        encrypted = cipher.update(raw) + cipher.finalize()
        return await self.client.post(USER_PATH + suffix, content=base64.b64encode(encrypted))

    async def login(self, farmer='99000000001', otp='246810'):
        payload={'userFarmerId':farmer,'userStateLgdCode':24}
        self.assertEqual((await self.user_request('/loginByFarmerId', payload)).status_code,200)
        response=await self.user_request('/validateLoginByFarmerId',dict(payload,otp=otp))
        self.assertEqual(response.status_code,200,response.text)
        user=response.json()['data']
        self.client.headers['Authorization']='Bearer '+user['userToken']
        return user

    async def shops(self, level='V', page=1):
        response=await self.client.post('/getRetailersByProductAvailabilityV4',
            json=dict(territoryLevel=level,pageNo=page,pageSize=3))
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    async def test_health_and_invalid_identity(self):
        health = (await self.client.get('/health')).json()
        self.assertTrue(health['mock']); self.assertFalse(health['forwards'])
        self.assertEqual(len(health['profiles']),6)
        for farmer,state in [('99000000009',24),('99000000001',27)]:
            response=await self.user_request('/loginByFarmerId',{'userFarmerId':farmer,'userStateLgdCode':state})
            self.assertEqual(response.status_code,400)

    async def test_wrong_otp_and_synthetic_success(self):
        payload={'userFarmerId':'99000000001','userStateLgdCode':24}
        await self.user_request('/loginByFarmerId',payload)
        response=await self.user_request('/validateLoginByFarmerId',dict(payload,otp='000000'))
        self.assertEqual(response.status_code,400)
        self.assertEqual((await self.login())['userFullName'],'Mock Farmer')

    async def test_legacy_booking_and_stock_failure(self):
        await self.login()
        self.assertEqual((await self.shops())['data'][0]['retailerName'],'Shree Pramukh Agro Center')
        for shop,valid in [(1,True),(0,False)]:
            response=await self.client.post('/createMultipleBookingV2',json=booking_payload(shop=shop))
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()['data']['isValid'],valid)

    async def test_mixed_order_rejections_paging_and_district_success(self):
        user=await self.login('99000000101')
        first,second=await self.shops(),await self.shops(page=2)
        self.assertEqual(first['totalPages'],2)
        self.assertFalse({s['retailerId'] for s in first['data']} & {s['retailerId'] for s in second['data']})
        for shop in (first['data'][-1],first['data'][1]):
            response=await self.client.post('/createMultipleBookingV2',json=booking_payload(user['userId'],shop['retailerId'],dap=True))
            self.assertFalse(response.json()['data']['isValid'])
        self.assertEqual((await self.shops('T'))['data'],[])
        district=await self.shops('D')
        response=await self.client.post('/createMultipleBookingV2',json=booking_payload(user['userId'],district['data'][0]['retailerId'],dap=True))
        self.assertTrue(response.json()['data']['isValid'])
        payloads=mock_ffs.backends[('test-session','99000000101')].booking_payloads
        self.assertEqual(len(payloads),3)
        for body in payloads:
            self.assertEqual([(p['productId'],p['noBagsRequested']) for p in body['bookingRequest'][0]['productLines']],[(1089,2),(1005,1)])

    async def test_resend_identity_replacement_and_session_isolation(self):
        first={'userFarmerId':'99000000102','userStateLgdCode':24}
        for _ in range(2):
            self.assertEqual((await self.user_request('/loginByFarmerId',first)).status_code,200)
        old=await self.user_request('/validateLoginByFarmerId',dict(first,otp='246810'))
        old_token=old.json()['data']['userToken']
        replacement={'userFarmerId':'99000000103','userStateLgdCode':24}
        await self.user_request('/loginByFarmerId',replacement)
        self.assertEqual((await self.user_request('/validateLoginByFarmerId',dict(replacement,otp='246810'))).status_code,400)
        self.assertEqual((await self.user_request('/validateLoginByFarmerId',dict(first,otp='246810'))).status_code,400)
        self.client.headers['Authorization']='Bearer '+old_token
        self.assertEqual((await self.client.post('/getCurrentSeasonAndYear')).status_code,401)
        user=await self.login('99000000103','135790')
        self.assertEqual(user['userFarmerId'],'99000000103')
        self.assertEqual(mock_ffs.backends[('test-session','99000000102')].count('/loginByFarmerId'),2)
        self.client.headers['X-Session-Id']='another-session'
        self.assertEqual((await self.client.post('/getCurrentSeasonAndYear')).status_code,401)

    async def test_ambiguous_shops_and_missing_location_evidence(self):
        await self.login('99000000104')
        shops=(await self.shops())['data']
        self.assertEqual([s['retailerName'] for s in shops[:2]],['MGC Rampur','LSCS Rampur'])
        self.assertNotEqual(shops[0]['retailerId'],shops[1]['retailerId'])
        await self.login('99000000105')
        district=(await self.shops('D'))['data'][0]
        self.assertEqual(district['retailerName'],'District Full Order Supplier')
        self.assertFalse(set(district) & {'tehsil','subDistrictLgdCode','address1','distance'})

    async def test_long_reference_and_future_expiry_are_isolated(self):
        from datetime import datetime
        user=await self.login('99000000106')
        response=await self.client.post('/createMultipleBookingV2',json=booking_payload(user['userId']))
        booking=response.json()['data']['bookingResults'][0]
        self.assertEqual(booking['procurementApplicationCode'],mock_ffs.LONG_REFERENCE)
        self.assertGreater(datetime.fromisoformat(booking['expiryDatetime']),datetime.now())
        await self.login()
        response=await self.client.post('/createMultipleBookingV2',json=booking_payload())
        self.assertEqual(response.json()['data']['bookingResults'][0]['procurementApplicationCode'],'PRC-TEST-001')


if __name__=='__main__':
    unittest.main()
