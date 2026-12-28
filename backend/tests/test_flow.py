import json, os, tempfile, unittest, threading, urllib.request, urllib.error, hmac, hashlib, io, uuid
from pathlib import Path
sys_path = str(Path(__file__).resolve().parents[1])
import sys
if sys_path not in sys.path: sys.path.insert(0, sys_path)
TMP=tempfile.NamedTemporaryFile(delete=False); TMP.close()
os.environ["JUICED_DB"]=TMP.name
os.environ["JUICED_DEV_WEBHOOK_SECRET"]="test-secret"
import app
from app import Handler, ThreadingHTTPServer
from PIL import Image
from pypdf import PdfWriter
from media_validation import save_media_upload, MediaQuotaExceeded, cleanup_orphaned_media, cleanup_orphaned_media
app.init_db()
with app.db() as c:
    import uuid
    lid,mid,rid=str(uuid.uuid4()),str(uuid.uuid4()),str(uuid.uuid4())
    c.execute("INSERT INTO locations(id,name) VALUES(?,?)",(lid,"Test Venue"))
    c.execute("INSERT INTO machines(id,public_code,display_name,location_id,status) VALUES(?,?,?,?,?)",(mid,"TEST-01","Test Machine",lid,"offline"))
    c.execute("INSERT INTO pricing_rules(id,machine_id,duration_minutes,amount_minor,currency) VALUES(?,?,?,?,?)",(rid,mid,30,600,"USD"))
    c.commit()
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
BASE=f"http://127.0.0.1:{server.server_port}"
def req(path, payload=None, headers=None):
    data=None if payload is None else json.dumps(payload,separators=(",",":"),sort_keys=True).encode()
    h={"Content-Type":"application/json"}; h.update(headers or {})
    r=urllib.request.Request(BASE+path,data=data,headers=h,method="GET" if payload is None else "POST")
    try:
        with urllib.request.urlopen(r) as x: return x.status,json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code,json.loads(e.read())
class FlowTests(unittest.TestCase):
    def test_admin_api_requires_configured_bearer_token(self):
        old=os.environ.get("JUICED_ADMIN_TOKEN")
        try:
            os.environ["JUICED_ADMIN_TOKEN"]="x"*40
            s,_=req("/api/v1/admin/overview")
            self.assertEqual(s,401)
            s,b=req("/api/v1/admin/overview",headers={"Authorization":"Bearer "+"x"*40})
            self.assertEqual(s,200)
            s,_=req("/api/v1/admin/overview",headers={"Authorization":"Bearer wrong"})
            self.assertEqual(s,401)
        finally:
            if old is None: os.environ.pop("JUICED_ADMIN_TOKEN",None)
            else: os.environ["JUICED_ADMIN_TOKEN"]=old

    def test_admin_post_requires_configured_bearer_token(self):
        old=os.environ.get("JUICED_ADMIN_TOKEN")
        try:
            os.environ["JUICED_ADMIN_TOKEN"]="y"*40
            s,_=req("/api/v1/admin/locations",{"name":"Blocked"})
            self.assertEqual(s,401)
            s,b=req("/api/v1/admin/locations",{"name":"Authorized"},{"Authorization":"Bearer "+"y"*40})
            self.assertEqual(s,201)
        finally:
            if old is None: os.environ.pop("JUICED_ADMIN_TOKEN",None)
            else: os.environ["JUICED_ADMIN_TOKEN"]=old

    def test_audit_endpoint_returns_recent_events_and_clamps_limit(self):
        req("/api/v1/admin/locations",{"name":"Audit Venue"})
        s,b=req("/api/v1/admin/audit?limit=999")
        self.assertEqual(s,200); self.assertEqual(b["limit"],200)
        self.assertTrue(any(x["action"]=="location.created" for x in b["items"]))
        s,_=req("/api/v1/admin/audit?limit=abc")
        self.assertEqual(s,400)

    def test_bank_assignment_prevents_slot_collision(self):
        req("/api/v1/admin/machines/register",{"public_code":"SLOT-2","display_name":"Slot Test"})
        req("/api/v1/admin/banks/register",{"serial_number":"BANK-A","model":"TP6000","machine_code":"TEST-01","slot_number":1})
        req("/api/v1/admin/banks/register",{"serial_number":"BANK-B","model":"TP6000"})
        s,b=req("/api/v1/admin/banks/assign",{"serial_number":"BANK-B","machine_code":"TEST-01","slot_number":1})
        self.assertEqual(s,409)
        s,b=req("/api/v1/admin/banks/assign",{"serial_number":"BANK-B","machine_code":"TEST-01","slot_number":2})
        self.assertEqual(s,200); self.assertFalse(b["hardware_control_enabled"])

    def test_kiosk_ads_only_serves_active_targeted_https_creatives(self):
        req("/api/v1/admin/campaigns",{"name":"Kiosk Promo","creative_url":"https://example.com/promo.jpg","machine_codes":["TEST-01"],"status":"active"})
        s,b=req("/api/v1/kiosk/ads?machine=TEST-01")
        self.assertEqual(s,200); self.assertEqual(b["count"],1)
        req("/api/v1/admin/campaigns",{"name":"Unsafe Promo","creative_url":"javascript:alert(1)","machine_codes":["TEST-01"],"status":"active"})
        s,b=req("/api/v1/kiosk/ads?machine=TEST-01")
        self.assertEqual(s,200); self.assertEqual(b["count"],1)

    def test_admin_media_upload_and_public_asset_delivery(self):
        image=Image.new("RGB",(2,2),(20,40,60)); buffer=io.BytesIO(); image.save(buffer,format="PNG")
        payload=buffer.getvalue()
        request=urllib.request.Request(BASE+"/api/v1/admin/ads/upload",data=payload,headers={"Content-Type":"image/png"},method="POST")
        with urllib.request.urlopen(request) as response:
            self.assertEqual(response.status,201); uploaded=json.loads(response.read())
        self.assertEqual(uploaded["media_type"],"image")
        self.assertEqual(uploaded["sha256"],hashlib.sha256(payload).hexdigest())
        with urllib.request.urlopen(BASE+uploaded["url"]) as response:
            self.assertEqual(response.status,200); self.assertEqual(response.headers["Content-Type"],"image/png")
            self.assertEqual(response.headers["X-Content-Type-Options"],"nosniff")
            self.assertEqual(response.read(),payload)
        filename=uploaded["url"].rsplit("/",1)[-1]; folder=app.ROOT/"uploads"/"ads"
        (folder/filename).unlink(missing_ok=True); (folder/(filename.rsplit(".",1)[0]+".json")).unlink(missing_ok=True)

    def test_admin_media_upload_rejects_malformed_image_and_mime_mismatch(self):
        malformed=b"\x89PNG\r\n\x1a\nnot-a-png"
        image=Image.new("RGB",(2,2),(1,2,3)); buffer=io.BytesIO(); image.save(buffer,format="PNG")
        valid_png=buffer.getvalue()
        for mime,payload in (("image/png",malformed),("image/jpeg",valid_png)):
            request=urllib.request.Request(BASE+"/api/v1/admin/ads/upload",data=payload,headers={"Content-Type":mime},method="POST")
            with self.assertRaises(urllib.error.HTTPError) as raised:
                urllib.request.urlopen(request)
            self.assertEqual(raised.exception.code,415)

    def test_admin_media_upload_rejects_oversized_image_dimensions(self):
        image=Image.new("RGB",(8193,1)); buffer=io.BytesIO(); image.save(buffer,format="PNG")
        request=urllib.request.Request(BASE+"/api/v1/admin/ads/upload",data=buffer.getvalue(),headers={"Content-Type":"image/png"},method="POST")
        with self.assertRaises(urllib.error.HTTPError) as raised:
            urllib.request.urlopen(request)
        self.assertEqual(raised.exception.code,415)

    def test_admin_media_upload_validates_pdf_and_serves_as_attachment(self):
        writer=PdfWriter(); writer.add_blank_page(width=72,height=72)
        buffer=io.BytesIO(); writer.write(buffer); payload=buffer.getvalue()
        request=urllib.request.Request(BASE+"/api/v1/admin/ads/upload",data=payload,headers={"Content-Type":"application/pdf"},method="POST")
        with urllib.request.urlopen(request) as response:
            uploaded=json.loads(response.read())
        with urllib.request.urlopen(BASE+uploaded["url"]) as response:
            self.assertEqual(response.headers["Content-Type"],"application/pdf")
            self.assertIn("attachment",response.headers["Content-Disposition"])
            self.assertEqual(response.read(),payload)
        filename=uploaded["url"].rsplit("/",1)[-1]; folder=app.ROOT/"uploads"/"ads"
        (folder/filename).unlink(missing_ok=True); (folder/(filename.rsplit(".",1)[0]+".json")).unlink(missing_ok=True)

    def test_admin_media_upload_quota_is_serialized_across_concurrent_writers(self):
        image=Image.new("RGB",(2,2),(1,2,3)); buffer=io.BytesIO(); image.save(buffer,format="PNG")
        payload=buffer.getvalue()
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory); barrier=threading.Barrier(3); outcomes=[]
            def upload():
                barrier.wait()
                try:
                    save_media_upload(payload,"image/png",folder,total_limit=len(payload)+1)
                    outcomes.append("saved")
                except MediaQuotaExceeded:
                    outcomes.append("quota")
            workers=[threading.Thread(target=upload) for _ in range(2)]
            for worker in workers: worker.start()
            barrier.wait()
            for worker in workers: worker.join(timeout=3)
            self.assertEqual(sorted(outcomes),["quota","saved"])
            self.assertEqual(len(list(folder.glob("*.png"))),1)

    def test_campaign_rejects_missing_or_mismatched_uploaded_creative(self):
        missing="/uploads/ads/"+uuid.uuid4().hex+".png"
        s,_=req("/api/v1/admin/campaigns",{"name":"Missing media","creative_url":missing,"creative_type":"image","machine_codes":["TEST-01"]})
        self.assertEqual(s,400)
        image=Image.new("RGB",(2,2),(4,5,6)); buffer=io.BytesIO(); image.save(buffer,format="PNG")
        upload=urllib.request.Request(BASE+"/api/v1/admin/ads/upload",data=buffer.getvalue(),headers={"Content-Type":"image/png"},method="POST")
        with urllib.request.urlopen(upload) as response: uploaded=json.loads(response.read())
        s,_=req("/api/v1/admin/campaigns",{"name":"Wrong media type","creative_url":uploaded["url"],"creative_type":"video","machine_codes":["TEST-01"]})
        self.assertEqual(s,400)
        s,b=req("/api/v1/admin/campaigns",{"name":"Valid media","creative_url":uploaded["url"],"creative_type":"image","machine_codes":["TEST-01"]})
        self.assertEqual(s,201)
        self.assertTrue(b["campaign_id"])

    def test_orphan_cleanup_is_dry_run_first_and_preserves_referenced_media(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            orphan=folder/(uuid.uuid4().hex+".png")
            referenced=folder/(uuid.uuid4().hex+".png")
            for path in (orphan,referenced):
                path.write_bytes(b"fixture")
                os.utime(path,(100,100))
                path.with_suffix(".json").write_text('{"fixture":true}',encoding="utf-8")
            refs={"/uploads/ads/"+referenced.name}
            dry=cleanup_orphaned_media(folder,refs,3600,apply=False,now_timestamp=10000)
            self.assertEqual([x["filename"] for x in dry],[orphan.name])
            self.assertTrue(orphan.exists())
            applied=cleanup_orphaned_media(folder,refs,3600,apply=True,now_timestamp=10000)
            self.assertEqual([x["filename"] for x in applied],[orphan.name])
            self.assertFalse(orphan.exists())
            self.assertFalse(orphan.with_suffix(".json").exists())
            self.assertTrue(referenced.exists())
            self.assertTrue(referenced.with_suffix(".json").exists())

    def test_orphan_media_cleanup_dry_run_and_referenced_asset_protection(self):
        with tempfile.TemporaryDirectory() as directory:
            folder=Path(directory)
            orphan=folder/("a"*32+".png")
            referenced=folder/("b"*32+".png")
            orphan.write_bytes(b"orphan"); referenced.write_bytes(b"referenced")
            (orphan.with_suffix(".json")).write_text('{"content_type":"image/png"}')
            old=1_700_000_000
            os.utime(orphan,(old,old)); os.utime(referenced,(old,old))
            urls={"https://example.test/uploads/ads/"+referenced.name+"?cache=1"}
            dry=cleanup_orphaned_media(folder,urls,60,apply=False,now_timestamp=old+3600)
            self.assertEqual([item["filename"] for item in dry],[orphan.name])
            self.assertTrue(orphan.exists()); self.assertTrue(referenced.exists())
            removed=cleanup_orphaned_media(folder,urls,60,apply=True,now_timestamp=old+3600)
            self.assertEqual([item["filename"] for item in removed],[orphan.name])
            self.assertFalse(orphan.exists()); self.assertFalse(orphan.with_suffix(".json").exists())
            self.assertTrue(referenced.exists())

    def test_orphan_media_cleanup_ignores_non_uuid_and_symlink_paths(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as outside:
            folder=Path(directory); external=Path(outside)/"external.png"; external.write_bytes(b"outside")
            invalid=folder/"client-name.png"; invalid.write_bytes(b"not managed")
            link=folder/("c"*32+".png")
            link.symlink_to(external)
            result=cleanup_orphaned_media(folder,set(),0,apply=True)
            self.assertEqual(result,[])
            self.assertTrue(invalid.exists()); self.assertTrue(external.exists())
            self.assertTrue(link.is_symlink())

    def test_admin_media_upload_rejects_unsupported_type(self):
        request=urllib.request.Request(BASE+"/api/v1/admin/ads/upload",data=b"bad",headers={"Content-Type":"text/html"},method="POST")
        try:
            urllib.request.urlopen(request)
            self.fail("Unsupported upload should fail")
        except urllib.error.HTTPError as error:
            self.assertEqual(error.code,415)

    def test_health_hardware_off(self):
        s,b=req("/health"); self.assertEqual(s,200); self.assertFalse(b["hardware_enabled"])
    def test_quote_rental_payment_and_dedupe(self):
        s,q=req("/api/v1/rentals/quote",{"machine_id":mid,"duration_minutes":30})
        self.assertEqual(s,201); self.assertEqual(q["amount_minor"],600)
        s,r=req("/api/v1/rentals",{"quote_id":q["quote_id"],"customer_ref":"test-customer"},{"Idempotency-Key":"test-key-0001"})
        self.assertEqual(s,201); self.assertEqual(r["status"],"awaiting_payment")
        s,r2=req("/api/v1/rentals",{"quote_id":q["quote_id"],"customer_ref":"test-customer"},{"Idempotency-Key":"test-key-0001"})
        self.assertEqual(s,200); self.assertEqual(r2["rental_id"],r["rental_id"])
        event={"event_type":"payment.succeeded","rental_id":r["rental_id"],"payment_ref":"pay_test_1","event_ref":"evt_test_1","amount_minor":600,"currency":"USD"}
        raw=json.dumps(event,separators=(",",":"),sort_keys=True).encode()
        sig=hmac.new(b"test-secret",raw,hashlib.sha256).hexdigest()
        s,b=req("/api/v1/payments/webhooks/dev",event,{"X-JUICED-Signature":sig})
        self.assertEqual(s,200); self.assertEqual(b["rental_status"],"paid"); self.assertEqual(b["hardware_release"],"disabled")
        s,b=req("/api/v1/rentals/"+r["rental_id"])
        self.assertEqual(s,200); self.assertEqual(b["status"],"paid")
    def test_idempotency_key_cannot_be_reused_for_different_rental(self):
        s,q1=req("/api/v1/rentals/quote",{"machine_id":mid,"duration_minutes":30})
        self.assertEqual(s,201)
        s,q2=req("/api/v1/rentals/quote",{"machine_id":mid,"duration_minutes":30})
        self.assertEqual(s,201)
        s,_=req("/api/v1/rentals",{"quote_id":q1["quote_id"],"customer_ref":"customer-a"},{"Idempotency-Key":"same-key-0001"})
        self.assertEqual(s,201)
        s,b=req("/api/v1/rentals",{"quote_id":q2["quote_id"],"customer_ref":"customer-a"},{"Idempotency-Key":"same-key-0001"})
        self.assertEqual(s,409)

    def test_quote_rejects_invalid_duration_types_and_ranges(self):
        for duration in (0,-1,10081,True,"30",None):
            s,_=req("/api/v1/rentals/quote",{"machine_id":mid,"duration_minutes":duration})
            self.assertEqual(s,400,repr(duration))

    def test_idempotency_key_cannot_be_reused_for_another_customer(self):
        s,q=req("/api/v1/rentals/quote",{"machine_id":mid,"duration_minutes":30})
        self.assertEqual(s,201)
        s,_=req("/api/v1/rentals",{"quote_id":q["quote_id"],"customer_ref":"customer-a"},{"Idempotency-Key":"same-key-0002"})
        self.assertEqual(s,201)
        s,_=req("/api/v1/rentals",{"quote_id":q["quote_id"],"customer_ref":"customer-b"},{"Idempotency-Key":"same-key-0002"})
        self.assertEqual(s,409)

    def test_webhook_rejects_missing_payment_references(self):
        s,q=req("/api/v1/rentals/quote",{"machine_id":mid,"duration_minutes":30})
        self.assertEqual(s,201)

        s,r=req(
            "/api/v1/rentals",
            {"quote_id":q["quote_id"],"customer_ref":"webhook-validation"},
            {"Idempotency-Key":"webhook-validation-01"}
        )
        self.assertEqual(s,201)

        base={
            "event_type":"payment.succeeded",
            "rental_id":r["rental_id"],
            "payment_ref":"pay_validation",
            "event_ref":"evt_validation",
            "amount_minor":600,
            "currency":"USD"
        }

        for field in ("rental_id","payment_ref","event_ref"):
            for invalid in ("", "   ", None):
                event=dict(base)
                event[field]=invalid
                raw=json.dumps(event,separators=(",",":"),sort_keys=True).encode()
                sig=hmac.new(b"test-secret",raw,hashlib.sha256).hexdigest()
                status,_=req(
                    "/api/v1/payments/webhooks/dev",
                    event,
                    {"X-JUICED-Signature":sig}
                )
                self.assertEqual(status,400,(field,repr(invalid)))

        s,rental=req("/api/v1/rentals/"+r["rental_id"])
        self.assertEqual(s,200)
        self.assertEqual(rental["status"],"awaiting_payment")
    def test_bad_signature_rejected(self):
        s,_=req("/api/v1/payments/webhooks/dev",{"event_type":"payment.succeeded"},{"X-JUICED-Signature":"bad"})
        self.assertEqual(s,401)
    def test_unknown_machine_rejected(self):
        s,_=req("/api/v1/rentals/quote",{"machine_id":"missing","duration_minutes":30})
        self.assertEqual(s,404)
    def test_multiple_prices_and_admin_price_edit(self):
        s,b=req("/api/v1/machines/TEST-01/pricing")
        self.assertEqual(s,200); self.assertEqual([x["duration_minutes"] for x in b["pricing"]],[30])
        s,b=req("/api/v1/admin/pricing",{"machine_code":"TEST-01","duration_minutes":60,"amount_minor":900,"currency":"USD"})
        self.assertEqual(s,200); self.assertEqual(b["amount_minor"],900)
        s,b=req("/api/v1/machines/TEST-01/pricing")
        self.assertEqual(s,200); self.assertEqual([x["duration_minutes"] for x in b["pricing"]],[30,60])
        s,b=req("/api/v1/admin/pricing",{"machine_code":"TEST-01","duration_minutes":60,"amount_minor":1000,"currency":"USD"})
        self.assertEqual(s,200); self.assertEqual(b["amount_minor"],1000)
        s,b=req("/api/v1/machines/TEST-01/pricing")
        self.assertEqual([x["amount_minor"] for x in b["pricing"]],[600,1000])
    def test_kiosk_page_served(self):
        r=urllib.request.urlopen(BASE+"/kiosk?machine=TEST-01")
        self.assertEqual(r.status,200); self.assertIn(b"Choose your rental time",r.read())
    def test_dashboard_and_admin_views(self):
        s,b=req("/api/v1/admin/overview")
        self.assertEqual(s,200); self.assertIn("machines",b); self.assertFalse(b["hardware_enabled"])
        s,b=req("/api/v1/admin/rentals")
        self.assertEqual(s,200); self.assertIn("items",b)
        r=urllib.request.urlopen(BASE+"/")
        self.assertEqual(r.status,200)
        self.assertIn(b"JUICED",r.read())
    def test_disabled_adapter_never_sends_commands(self):
        sys_path = str(Path(__file__).resolve().parents[1])
        if sys_path not in sys.path: sys.path.insert(0,sys_path)
        from hardware_adapter import DisabledHardwareAdapter
        a=DisabledHardwareAdapter()
        self.assertFalse(a.release_slot("machine",1,"rental").accepted)
        self.assertFalse(a.confirm_return("machine",1,"rental").accepted)
    def test_rental_clock_starts_only_after_confirmed_dispense(self):
        from rental_lifecycle import RentalClock, activate_after_dispense
        base=RentalClock("r-1","bank-1")
        with self.assertRaises(ValueError): activate_after_dispense(base,"bank-1",False,"2026-12-26T12:00:00Z",30)
        with self.assertRaises(ValueError): activate_after_dispense(base,"wrong-bank",True,"2026-12-26T12:00:00Z",30)
        active=activate_after_dispense(base,"bank-1",True,"2026-12-26T12:00:00Z",30)
        self.assertEqual(active.status,"active")
        self.assertEqual(active.expires_at,"2026-12-26T12:30:00+00:00")

    def test_expiry_requires_physical_output_off_confirmation(self):
        from rental_lifecycle import RentalClock, activate_after_dispense, evaluate_expiry, confirm_output_disabled
        active=activate_after_dispense(RentalClock("r-2","bank-2"),"bank-2",True,"2026-12-26T12:00:00Z",30)
        self.assertEqual(evaluate_expiry(active,"2026-12-26T12:29:59Z").status,"active")
        pending=evaluate_expiry(active,"2026-12-26T12:30:00Z")
        self.assertEqual(pending.status,"expired_pending_cutoff")
        with self.assertRaises(ValueError): confirm_output_disabled(pending,"bank-2","r-2",False,"2026-12-26T12:30:01Z")
        with self.assertRaises(ValueError): confirm_output_disabled(pending,"wrong","r-2",True,"2026-12-26T12:30:01Z")
        expired=confirm_output_disabled(pending,"bank-2","r-2",True,"2026-12-26T12:30:02Z")
        self.assertEqual(expired.status,"expired")

    def test_return_requires_matching_bank_and_dock_confirmation(self):
        from rental_lifecycle import RentalClock, activate_after_dispense, confirm_return
        active=activate_after_dispense(RentalClock("r-3","bank-3"),"bank-3",True,"2026-12-26T12:00:00Z",30)
        with self.assertRaises(ValueError): confirm_return(active,"bank-3","r-3",False,"2026-12-26T12:10:00Z")
        with self.assertRaises(ValueError): confirm_return(active,"other","r-3",True,"2026-12-26T12:10:00Z")
        returned=confirm_return(active,"bank-3","r-3",True,"2026-12-26T12:10:00Z")
        self.assertEqual(returned.status,"returned")

    def test_location_creation_and_duplicate_protection(self):
        s,loc=req("/api/v1/admin/locations",{"name":"Pier 1","timezone":"America/New_York"})
        self.assertEqual(s,201); self.assertEqual(loc["status"],"active")
        s,_=req("/api/v1/admin/locations",{"name":"pier 1"})
        self.assertEqual(s,409)
        s,listing=req("/api/v1/admin/locations")
        self.assertEqual(s,200)
        self.assertTrue(any(x["id"]==loc["location_id"] for x in listing["items"]))

    def test_machine_registration_and_location_assignment(self):
        s,loc=req("/api/v1/admin/locations",{"name":"Beachfront Hotel"})
        self.assertEqual(s,201)
        s,m=req("/api/v1/admin/machines/register",{"public_code":"PCB-02","display_name":"Lobby Kiosk","location_id":loc["location_id"]})
        self.assertEqual(s,201); self.assertEqual(m["status"],"offline")
        s,listing=req("/api/v1/admin/machines")
        found=[x for x in listing["items"] if x["public_code"]=="PCB-02"][0]
        self.assertEqual(found["location_name"],"Beachfront Hotel")
        self.assertFalse(listing["hardware_control_enabled"])

    def test_machine_registration_rejects_duplicate_and_unknown_location(self):
        s,_=req("/api/v1/admin/machines/register",{"public_code":"TEST-01","display_name":"Duplicate"})
        self.assertEqual(s,409)
        s,_=req("/api/v1/admin/machines/register",{"public_code":"PCB-03","display_name":"Kiosk","location_id":"missing"})
        self.assertEqual(s,404)

    def test_location_rollup_counts_assigned_machines(self):
        s,loc=req("/api/v1/admin/locations",{"name":"Airport"})
        req("/api/v1/admin/machines/register",{"public_code":"AIR-01","display_name":"Gate Kiosk","location_id":loc["location_id"]})
        s,listing=req("/api/v1/admin/locations")
        item=[x for x in listing["items"] if x["id"]==loc["location_id"]][0]
        self.assertEqual(item["machine_count"],1)

    def test_power_bank_registration_and_inventory(self):
        s,b=req("/api/v1/admin/banks/register",{"serial_number":"JUICED-BANK-0001","model":"TP6000","machine_code":"TEST-01","slot_number":1})
        self.assertEqual(s,200); self.assertFalse(b["hardware_control_enabled"])
        s,inv=req("/api/v1/admin/banks")
        self.assertEqual(s,200); self.assertGreaterEqual(inv["count"],1)
        found=[x for x in inv["items"] if x["serial_number"]=="JUICED-BANK-0001"][0]
        self.assertEqual(found["status"],"available")

    def test_bank_telemetry_requires_registered_serial_and_valid_battery(self):
        s,_=req("/api/v1/admin/banks/heartbeat",{"serial_number":"UNKNOWN","battery_percent":80})
        self.assertEqual(s,404)
        req("/api/v1/admin/banks/register",{"serial_number":"JUICED-BANK-0002","model":"TP6000"})
        s,b=req("/api/v1/admin/banks/heartbeat",{"serial_number":"JUICED-BANK-0002","battery_percent":87,"firmware_version":"prototype-0.1"})
        self.assertEqual(s,200); self.assertEqual(b["battery_percent"],87)
        s,_=req("/api/v1/admin/banks/heartbeat",{"serial_number":"JUICED-BANK-0002","battery_percent":101})
        self.assertEqual(s,400)

    def test_duplicate_bank_serial_updates_same_inventory_record(self):
        s,a=req("/api/v1/admin/banks/register",{"serial_number":"JUICED-BANK-0003","model":"TP6000"})
        s,b=req("/api/v1/admin/banks/register",{"serial_number":"JUICED-BANK-0003","model":"TP6000-REV2","machine_code":"TEST-01","slot_number":2})
        self.assertEqual(s,200); self.assertEqual(a["bank_id"],b["bank_id"])
        s,inv=req("/api/v1/admin/banks")
        found=[x for x in inv["items"] if x["serial_number"]=="JUICED-BANK-0003"][0]
        self.assertEqual(found["model"],"TP6000-REV2"); self.assertEqual(found["slot_number"],2)

    def test_extension_quote_uses_original_rate_and_rounds_up(self):
        from rental_policy import extension_quote
        self.assertEqual(extension_quote(600,30,15)["amount_minor"],300)
        self.assertEqual(extension_quote(100,3,1)["amount_minor"],34)
        with self.assertRaises(ValueError): extension_quote(600,30,0)

    def test_overdue_policy_grace_period_and_cap(self):
        from rental_policy import OverduePolicy, overdue_quote
        policy=OverduePolicy(grace_minutes=5,late_fee_minor=300,late_fee_interval_minutes=60,max_late_fee_minor=600)
        self.assertEqual(overdue_quote("2026-12-26T12:00:00Z","2026-12-26T12:05:00Z",policy)["fee_minor"],0)
        self.assertEqual(overdue_quote("2026-12-26T12:00:00Z","2026-12-26T12:06:00Z",policy)["fee_minor"],300)
        self.assertEqual(overdue_quote("2026-12-26T12:00:00Z","2026-12-26T15:00:00Z",policy)["fee_minor"],600)

    def test_overdue_policy_rejects_timezone_naive_dates(self):
        from rental_policy import OverduePolicy, overdue_quote
        with self.assertRaises(ValueError):
            overdue_quote("2026-12-26T12:00:00","2026-12-26T13:00:00Z",OverduePolicy())

    def test_maintenance_ticket_create_list_resolve(self):
        status,created=req("/api/v1/admin/maintenance",{"machine_code":"TEST-01","category":"screen","description":"Touchscreen unresponsive","priority":"high"})
        self.assertEqual(status,201); self.assertEqual(created["status"],"open")
        status,listing=req("/api/v1/admin/maintenance")
        self.assertEqual(status,200); self.assertTrue(any(x["id"]==created["maintenance_id"] for x in listing["items"]))
        status,resolved=req("/api/v1/admin/maintenance/"+created["maintenance_id"]+"/resolve",{})
        self.assertEqual(status,200); self.assertEqual(resolved["status"],"resolved")
        status,_=req("/api/v1/admin/maintenance/"+created["maintenance_id"]+"/resolve",{})
        self.assertEqual(status,409)

    def test_maintenance_rejects_unknown_machine_and_bad_priority(self):
        status,_=req("/api/v1/admin/maintenance",{"machine_code":"NOPE","category":"repair","description":"Issue"})
        self.assertEqual(status,404)
        status,_=req("/api/v1/admin/maintenance",{"machine_code":"TEST-01","category":"repair","description":"Issue","priority":"impossible"})
        self.assertEqual(status,400)

    def test_support_case_create_update_and_audit(self):
        status,case=req("/api/v1/admin/support-cases",{"category":"payment_question","description":"Customer says receipt missing","machine_code":"TEST-01","contact_ref":"cust-ref-01","priority":"normal"})
        self.assertEqual(status,201); self.assertEqual(case["status"],"open")
        status,listing=req("/api/v1/admin/support-cases")
        self.assertEqual(status,200); self.assertTrue(any(x["id"]==case["case_id"] for x in listing["items"]))
        status,updated=req("/api/v1/admin/support-cases/"+case["case_id"]+"/status",{"status":"in_progress"})
        self.assertEqual(status,200); self.assertEqual(updated["status"],"in_progress")
        status,_=req("/api/v1/admin/support-cases/"+case["case_id"]+"/status",{"status":"invalid"})
        self.assertEqual(status,400)


    def test_customer_created_automatically_and_history_available(self):
        s,q=req('/api/v1/rentals/quote',{'machine_id':mid,'duration_minutes':30})
        s,r=req('/api/v1/rentals',{'quote_id':q['quote_id'],'customer_ref':'customer-history-1'},{'Idempotency-Key':'customer-history-key'})
        self.assertEqual(s,201)
        s,customers=req('/api/v1/admin/customers')
        self.assertEqual(s,200)
        customer=[x for x in customers['items'] if x['customer_ref']=='customer-history-1'][0]
        self.assertEqual(customer['rental_count'],1)
        s,history=req('/api/v1/admin/customers/customer-history-1/rentals')
        self.assertEqual(s,200); self.assertEqual(history['items'][0]['rental_id'],r['rental_id'])

    def test_customer_registration_validation_and_duplicate(self):
        s,c=req('/api/v1/admin/customers',{'customer_ref':'manual-customer','display_name':'Jamie','email':'jamie@example.com'})
        self.assertEqual(s,201)
        s,_=req('/api/v1/admin/customers',{'customer_ref':'manual-customer'})
        self.assertEqual(s,409)
        s,_=req('/api/v1/admin/customers',{'customer_ref':'bad-email','email':'not-an-email'})
        self.assertEqual(s,400)

    def test_campaign_create_target_validation_and_status(self):
        s,c=req('/api/v1/admin/campaigns',{'name':'Venue launch','machine_codes':['TEST-01'],'status':'active','creative_type':'image'})
        self.assertEqual(s,201); cid=c['campaign_id']
        s,listing=req('/api/v1/admin/campaigns')
        self.assertEqual(s,200); self.assertEqual(listing['items'][0]['machine_count'],1)
        s,event=req('/api/v1/admin/ad-events',{'campaign_id':cid,'machine_code':'TEST-01','event_type':'impression'})
        self.assertEqual(s,201)
        s,listing=req('/api/v1/admin/campaigns')
        self.assertEqual(listing['items'][0]['impressions'],1)
        s,_=req('/api/v1/admin/campaigns/'+cid+'/status',{'status':'paused'})
        self.assertEqual(s,200)
        s,_=req('/api/v1/admin/ad-events',{'campaign_id':cid,'machine_code':'TEST-01','event_type':'click'})
        self.assertEqual(s,409)

    def test_campaign_duration_seconds_saved_and_served_to_target_machine(self):
        s,_=req("/api/v1/admin/machines/register",{"public_code":"TIMED-01","display_name":"Timed Ad Test"})
        self.assertEqual(s,201)
        s,b=req("/api/v1/admin/campaigns",{"name":"Timed Promo","creative_url":"https://example.com/promo.jpg","machine_codes":["TIMED-01"],"duration_seconds":17,"status":"active"})
        self.assertEqual(s,201); self.assertEqual(b["duration_seconds"],17)
        s,b=req("/api/v1/kiosk/ads?machine=TIMED-01")
        self.assertEqual(s,200)
        promo=next(x for x in b["items"] if x["name"]=="Timed Promo")
        self.assertEqual(promo["duration_seconds"],17)
        s,b=req("/api/v1/admin/campaigns",{"name":"Bad Duration","machine_codes":["TIMED-01"],"duration_seconds":0})
        self.assertEqual(s,400)

    def test_campaign_rejects_untargeted_machine_and_bad_status(self):
        s,c=req('/api/v1/admin/campaigns',{'name':'Targeted','machine_codes':[],'status':'active'})
        self.assertEqual(s,201)
        s,_=req('/api/v1/admin/ad-events',{'campaign_id':c['campaign_id'],'machine_code':'TEST-01','event_type':'impression'})
        self.assertEqual(s,403)
        s,_=req('/api/v1/admin/campaigns',{'name':'Bad','status':'launched'})
        self.assertEqual(s,400)

    def test_inventory_status_changes_are_audited_and_do_not_control_hardware(self):
        req('/api/v1/admin/banks/register',{'serial_number':'INV-STATUS-1','model':'TP6000'})
        s,b=req('/api/v1/admin/inventory/status',{'serial_number':'INV-STATUS-1','status':'maintenance'})
        self.assertEqual(s,200); self.assertFalse(b['hardware_control_enabled'])
        s,inv=req('/api/v1/admin/banks')
        self.assertEqual([x for x in inv['items'] if x['serial_number']=='INV-STATUS-1'][0]['status'],'maintenance')
        s,_=req('/api/v1/admin/inventory/status',{'serial_number':'INV-STATUS-1','status':'unknown'})
        self.assertEqual(s,400)

    def test_extension_quote_persists_but_does_not_claim_payment(self):
        s,q=req('/api/v1/rentals/quote',{'machine_id':mid,'duration_minutes':30})
        s,r=req('/api/v1/rentals',{'quote_id':q['quote_id'],'customer_ref':'extension-customer'},{'Idempotency-Key':'extension-rental-key'})
        event={'event_type':'payment.succeeded','rental_id':r['rental_id'],'payment_ref':'extension-pay-1','event_ref':'extension-evt-1','amount_minor':600,'currency':'USD'}
        raw=json.dumps(event,separators=(',',':'),sort_keys=True).encode(); sig=hmac.new(b'test-secret',raw,hashlib.sha256).hexdigest()
        req('/api/v1/payments/webhooks/dev',event,{'X-JUICED-Signature':sig})
        s,e=req('/api/v1/admin/rentals/'+r['rental_id']+'/extension-quote',{'extension_minutes':15})
        self.assertEqual(s,201); self.assertEqual(e['amount_minor'],300); self.assertEqual(e['status'],'quoted')
        self.assertIn('not connected',e['note'])

    def test_overdue_preview_and_reports(self):
        s,o=req('/api/v1/admin/rentals/overdue-preview',{'expires_at':'2026-12-26T12:00:00Z','as_of':'2026-12-26T13:06:00Z','grace_minutes':5,'fee_minor':300,'interval_minutes':60,'cap_minor':900})
        self.assertEqual(s,200); self.assertEqual(o['preview']['fee_minor'],600)
        s,report=req('/api/v1/admin/reports')
        self.assertEqual(s,200); self.assertIn('totals',report); self.assertIn('locations',report)
        s,_=req('/api/v1/admin/reports?start=2026-12-26T00:00:00Z')
        self.assertEqual(s,400)

    def test_location_update_and_machine_reassignment(self):
        s,loc=req('/api/v1/admin/locations',{'name':'Venue Before'})
        s,updated=req('/api/v1/admin/locations/'+loc['location_id']+'/update',{'name':'Venue After','timezone':'America/New_York','status':'active'})
        self.assertEqual(s,200); self.assertEqual(updated['name'],'Venue After')
        s,m=req('/api/v1/admin/machines/register',{'public_code':'MOVE-01','display_name':'Movable Kiosk'})
        s,assigned=req('/api/v1/admin/machines/'+m['machine_id']+'/assign',{'location_id':loc['location_id']})
        self.assertEqual(s,200); self.assertEqual(assigned['location_id'],loc['location_id'])
        s,_=req('/api/v1/admin/locations/'+loc['location_id']+'/update',{'name':'Venue After','timezone':'America/New_York','status':'inactive'})
        self.assertEqual(s,200)
        s,_=req('/api/v1/admin/machines/'+m['machine_id']+'/assign',{'location_id':loc['location_id']})
        self.assertEqual(s,404)

    def test_new_machine_receives_standard_rental_packages(self):
        s,m=req('/api/v1/admin/machines/register',{'public_code':'DEFAULT-PRICES','display_name':'Default Prices Machine'})
        self.assertEqual(s,201)
        s,d=req('/api/v1/machines/DEFAULT-PRICES/pricing')
        self.assertEqual(s,200)
        self.assertEqual([(x['duration_minutes'],x['amount_minor']) for x in d['pricing']],[(15,300),(30,600),(60,800),(1440,2000)])

    def test_pricing_can_be_edited_and_deleted(self):
        s,m=req('/api/v1/admin/machines/register',{'public_code':'PRICE-CRUD','display_name':'Price CRUD'})
        s,d=req('/api/v1/machines/PRICE-CRUD/pricing')
        rule=next(x for x in d['pricing'] if x['duration_minutes']==15)
        s,u=req('/api/v1/admin/pricing/'+rule['id']+'/update',{'duration_minutes':20,'amount_minor':450,'active':True})
        self.assertEqual(s,200)
        s,d=req('/api/v1/machines/PRICE-CRUD/pricing')
        self.assertIn((20,450),[(x['duration_minutes'],x['amount_minor']) for x in d['pricing']])
        s,deleted=req('/api/v1/admin/pricing/'+rule['id']+'/delete',{})
        self.assertEqual(s,200)
        s,d=req('/api/v1/machines/PRICE-CRUD/pricing')
        self.assertNotIn(20,[x['duration_minutes'] for x in d['pricing']])

    def test_battery_health_summary_flags_low_battery_and_health(self):
        req('/api/v1/admin/banks/register',{'serial_number':'BANK-ALERT-01','model':'TestBank','machine_code':'TEST-01','slot_number':9})
        s,_=req('/api/v1/admin/banks/heartbeat',{'serial_number':'BANK-ALERT-01','battery_percent':12,'battery_health_percent':65,'health_status':'replace_soon','charging_status':'not_charging'})
        self.assertEqual(s,200)
        s,d=req('/api/v1/admin/battery-health')
        self.assertEqual(s,200)
        self.assertGreaterEqual(d['low_battery'],1)
        self.assertGreaterEqual(d['low_health'],1)
        self.assertEqual(d['telemetry_trust'],'unverified_development_data')
        self.assertFalse(d['hardware_control_enabled'])

    def test_battery_telemetry_accepts_health_and_charging_state(self):
        req('/api/v1/admin/banks/register',{'serial_number':'BANK-HEALTH-01','model':'TestBank','machine_code':'TEST-01','slot_number':8})
        s,d=req('/api/v1/admin/banks/heartbeat',{'serial_number':'BANK-HEALTH-01','battery_percent':78,'battery_health_percent':93,'health_status':'good','charging_status':'charging'})
        self.assertEqual(s,200); self.assertEqual(d['battery_health_percent'],93); self.assertEqual(d['charging_status'],'charging')
        s,b=req('/api/v1/admin/banks')
        bank=next(x for x in b['items'] if x['serial_number']=='BANK-HEALTH-01')
        self.assertEqual(bank['battery_percent'],78); self.assertEqual(bank['battery_health_percent'],93); self.assertEqual(bank['health_status'],'good')

if __name__=="__main__": unittest.main()
