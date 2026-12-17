-- Portfolio inquiry payment lifecycle; apply through the reviewed Supabase migration process.
ALTER TABLE public.portfolio_inquiries
    ADD COLUMN IF NOT EXISTS deal_status text NOT NULL DEFAULT 'NEW_LEAD',
    ADD COLUMN IF NOT EXISTS approved_amount_usd numeric(12,2),
    ADD COLUMN IF NOT EXISTS invoice_id text,
    ADD COLUMN IF NOT EXISTS invoice_url text,
    ADD COLUMN IF NOT EXISTS payment_txid text,
    ADD COLUMN IF NOT EXISTS payment_confirmed_at timestamptz;

ALTER TABLE public.portfolio_inquiries DROP CONSTRAINT IF EXISTS portfolio_inquiries_deal_status_check;
ALTER TABLE public.portfolio_inquiries ADD CONSTRAINT portfolio_inquiries_deal_status_check
CHECK (deal_status IN ('NEW_LEAD','SCOPE_REVIEW','PROPOSAL_SENT','PAYMENT_PENDING','PAID','DELIVERING','COMPLETED'));

CREATE UNIQUE INDEX IF NOT EXISTS portfolio_inquiries_invoice_id_uidx
ON public.portfolio_inquiries(invoice_id) WHERE invoice_id IS NOT NULL;

ALTER TABLE public.portfolio_inquiries ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.portfolio_inquiries FROM anon, authenticated;
GRANT INSERT ON TABLE public.portfolio_inquiries TO anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.portfolio_inquiries TO service_role;

DROP POLICY IF EXISTS portfolio_inquiries_anon_insert ON public.portfolio_inquiries;
CREATE POLICY portfolio_inquiries_anon_insert ON public.portfolio_inquiries FOR INSERT TO anon
WITH CHECK (deal_status='NEW_LEAD' AND approved_amount_usd IS NULL AND invoice_id IS NULL
AND invoice_url IS NULL AND payment_txid IS NULL AND payment_confirmed_at IS NULL);
DROP POLICY IF EXISTS portfolio_inquiries_service_role_all ON public.portfolio_inquiries;
CREATE POLICY portfolio_inquiries_service_role_all ON public.portfolio_inquiries FOR ALL TO service_role
USING (true) WITH CHECK (true);

CREATE TABLE IF NOT EXISTS public.portfolio_payment_events (
 invoice_id text PRIMARY KEY, inquiry_id text NOT NULL, payment_txid text,
 event_sha256 text NOT NULL, confirmed_at timestamptz NOT NULL DEFAULT now(),
 discord_alert_status text NOT NULL DEFAULT 'PENDING' CHECK (discord_alert_status IN ('PENDING','SENT','FAILED')),
 discord_alert_attempted_at timestamptz
);
ALTER TABLE public.portfolio_payment_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.portfolio_payment_events FROM anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON TABLE public.portfolio_payment_events TO service_role;
DROP POLICY IF EXISTS portfolio_payment_events_service_role_all ON public.portfolio_payment_events;
CREATE POLICY portfolio_payment_events_service_role_all ON public.portfolio_payment_events FOR ALL TO service_role
USING (true) WITH CHECK (true);

CREATE OR REPLACE FUNCTION public.confirm_portfolio_payment(
 p_invoice_id text, p_order_id text, p_payment_txid text, p_event_hash text,
 p_paid_amount_usd numeric, p_pay_currency text
) RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
DECLARE v_row record;
BEGIN
 SELECT id,business_name,client_email,project_tier,approved_amount_usd,deal_status
 INTO v_row FROM public.portfolio_inquiries WHERE invoice_id=p_invoice_id FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('confirmed',false,'reason','invoice_not_found'); END IF;
 IF v_row.id::text <> coalesce(p_order_id, '') THEN
  RETURN jsonb_build_object('confirmed',false,'reason','order_id_mismatch');
 END IF;
 IF v_row.deal_status <> 'PAYMENT_PENDING' THEN
  RETURN jsonb_build_object('confirmed',false,'reason','not_pending');
 END IF;
 IF lower(coalesce(p_pay_currency,'')) <> 'usdtbsc' OR v_row.approved_amount_usd IS NULL
    OR p_paid_amount_usd <> v_row.approved_amount_usd THEN
  RETURN jsonb_build_object('confirmed',false,'reason','amount_or_currency_mismatch');
 END IF;
 INSERT INTO public.portfolio_payment_events(invoice_id,inquiry_id,payment_txid,event_sha256,confirmed_at)
 VALUES(p_invoice_id,v_row.id::text,nullif(p_payment_txid,''),p_event_hash,now())
 ON CONFLICT(invoice_id) DO NOTHING;
 IF NOT FOUND THEN RETURN jsonb_build_object('confirmed',false,'reason','duplicate_invoice_event'); END IF;

 UPDATE public.portfolio_inquiries SET deal_status='PAID',payment_txid=nullif(p_payment_txid,''),
 payment_confirmed_at=now() WHERE id=v_row.id AND deal_status='PAYMENT_PENDING';
 IF NOT FOUND THEN
  RAISE EXCEPTION 'Payment state changed during locked confirmation';
 END IF;
 RETURN jsonb_build_object('confirmed',true,'inquiry_id',v_row.id::text,'business_name',v_row.business_name,
 'client_email',v_row.client_email,'project_tier',v_row.project_tier,'approved_amount_usd',v_row.approved_amount_usd);
END; $$;

REVOKE ALL ON FUNCTION public.confirm_portfolio_payment(text,text,text,text,numeric,text) FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.confirm_portfolio_payment(text,text,text,text,numeric,text) TO service_role;


-- Append-only state-transition audit log for all deal lifecycle changes.
CREATE TABLE IF NOT EXISTS public.portfolio_deal_status_events (
 event_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 inquiry_id text NOT NULL,
 old_status text,
 new_status text NOT NULL,
 changed_at timestamptz NOT NULL DEFAULT now(),
 changed_by text NOT NULL DEFAULT current_user
);
ALTER TABLE public.portfolio_deal_status_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.portfolio_deal_status_events FROM anon, authenticated;
GRANT SELECT, INSERT ON TABLE public.portfolio_deal_status_events TO service_role;
DROP POLICY IF EXISTS portfolio_deal_status_events_service_role_all ON public.portfolio_deal_status_events;
CREATE POLICY portfolio_deal_status_events_service_role_all ON public.portfolio_deal_status_events
 FOR ALL TO service_role USING (true) WITH CHECK (true);

CREATE OR REPLACE FUNCTION public.log_portfolio_deal_status_change()
RETURNS trigger LANGUAGE plpgsql SECURITY INVOKER SET search_path = '' AS $$
BEGIN
 IF OLD.deal_status IS DISTINCT FROM NEW.deal_status THEN
  INSERT INTO public.portfolio_deal_status_events(inquiry_id,old_status,new_status,changed_at,changed_by)
  VALUES(NEW.id::text,OLD.deal_status,NEW.deal_status,now(),current_user);
 END IF;
 RETURN NEW;
END; $$;
REVOKE ALL ON FUNCTION public.log_portfolio_deal_status_change() FROM PUBLIC,anon,authenticated;
GRANT EXECUTE ON FUNCTION public.log_portfolio_deal_status_change() TO service_role;
DROP TRIGGER IF EXISTS portfolio_inquiries_log_status_change ON public.portfolio_inquiries;
CREATE TRIGGER portfolio_inquiries_log_status_change
AFTER UPDATE OF deal_status ON public.portfolio_inquiries
FOR EACH ROW EXECUTE FUNCTION public.log_portfolio_deal_status_change();

GRANT USAGE, SELECT ON SEQUENCE public.portfolio_deal_status_events_event_id_seq TO service_role;
