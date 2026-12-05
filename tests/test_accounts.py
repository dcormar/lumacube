import os
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'plugin.video.lumacube', 'resources', 'lib'))
from lumacube.accounts import Secrets, authenticate, account_status, access_token, trakt_watchlist, Cancelled, HTTPError, RD_ID

class FakeTransport:
    def __init__(self, replies): self.replies, self.calls = list(replies), []
    def request(self, method, url, data=None, headers=None, form=False):
        self.calls.append((method,url,data,headers,form))
        value=self.replies.pop(0)
        if isinstance(value,Exception): raise value
        return value

class FastEvent:
    def __init__(self): self.cancel=False
    def is_set(self): return self.cancel
    def wait(self, seconds): return self.cancel

class AccountTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.secrets=Secrets(self.temp.name); self.event=FastEvent(); self.codes=[]
    def tearDown(self): self.temp.cleanup()
    def show(self,*args): self.codes.append(args)
    def test_alldebrid_pin_and_real_account(self):
        t=FakeTransport([{'status':'success','data':{'pin':'ABCD','check':'check','expires_in':600,'base_url':'https://alldebrid.com/pin/'}}, {'status':'success','data':{'activated':False}}, {'status':'success','data':{'activated':True,'apikey':'private'}}, {'status':'success','data':{'user':{'username':'ana','isPremium':True}}}])
        authenticate('alldebrid',t,self.secrets,self.event,self.show)
        self.assertEqual(self.codes[0][1],'ABCD')
        self.assertEqual(self.secrets.get('alldebrid')['access_token'],'private')
        self.assertEqual(account_status('alldebrid',t,self.secrets)['usuario'],'ana')
        self.assertTrue(t.calls[1][4]); self.assertEqual(os.stat(self.secrets.path).st_mode & 0o777, 0o600)
        self.secrets.put('alldebrid',None); self.assertIsNone(self.secrets.get('alldebrid'))
    def test_real_debrid_uses_public_client_and_per_user_credentials(self):
        t=FakeTransport([{'device_code':'device','user_code':'CODE','verification_url':'https://real-debrid.com/device','expires_in':60,'interval':1},HTTPError(403),{'client_id':'individual','client_secret':'secret'},{'access_token':'access','refresh_token':'refresh','expires_in':3600}])
        authenticate('realdebrid',t,self.secrets,self.event,self.show)
        self.assertIn(RD_ID,t.calls[0][1]); self.assertEqual(self.secrets.get('realdebrid')['client_secret'],'secret')
        self.assertEqual(t.calls[-1][2]['client_id'],'individual')
    def test_trakt_pending_and_slow_down(self):
        t=FakeTransport([{'device_code':'device','user_code':'CODE','verification_url':'https://auth.trakt.tv/activate','expires_in':60,'interval':1},HTTPError(400), HTTPError(429), {'access_token':'access','refresh_token':'refresh','expires_in':3600}])
        authenticate('trakt',t,self.secrets,self.event,self.show,'id')
        self.assertEqual(self.secrets.get('trakt')['client_id'],'id')
        self.assertNotIn('client_secret',t.calls[-1][2])
    def test_cancel_does_not_save_credentials(self):
        t=FakeTransport([{'device_code':'device','user_code':'CODE','verification_url':'https://auth.trakt.tv/activate','expires_in':60,'interval':1}])
        def cancel_on_show(*args): self.event.cancel=True
        with self.assertRaises(Cancelled): authenticate('trakt',t,self.secrets,self.event,cancel_on_show,'id')
        self.assertIsNone(self.secrets.get('trakt'))
    def test_trakt_refresh_rotates_credentials(self):
        self.secrets.put('trakt',{'client_id':'id','access_token':'old','refresh_token':'one','obtained_at':0,'expires_in':10})
        t=FakeTransport([{'access_token':'new','refresh_token':'two','expires_in':600}])
        self.assertEqual(access_token('trakt',t,self.secrets),'new')
        self.assertEqual(self.secrets.get('trakt')['refresh_token'],'two')
        self.assertEqual(t.calls[0][2]['refresh_token'],'one')
        self.assertEqual(t.calls[0][2]['redirect_uri'],'https://dcormar.github.io/lumacube/')
    def test_trakt_watchlist_conversion_and_auth_header(self):
        self.secrets.put('trakt', {'client_id':'id','access_token':'secret','refresh_token':'refresh','obtained_at':time.time(),'expires_in':1000})
        t=FakeTransport([[{'type':'show','show':{'title':'Series','year':2024,'ids':{'tmdb':123}}}]])
        rows=trakt_watchlist(t,self.secrets)
        self.assertEqual((rows[0]['title'],rows[0]['kind'],rows[0]['tmdb_id']),('Series','tv',123))
        self.assertEqual(t.calls[0][3]['Authorization'],'Bearer secret')

    def test_trakt_requires_client_id(self):
        with self.assertRaisesRegex(Exception,'Client ID'): authenticate('trakt',FakeTransport([]),self.secrets,self.event,self.show)

if __name__ == '__main__': unittest.main()
