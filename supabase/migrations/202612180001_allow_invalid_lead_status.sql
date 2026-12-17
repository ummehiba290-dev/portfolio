ALTER TABLE portfolio_inquiries
  DROP CONSTRAINT IF EXISTS portfolio_inquiries_deal_status_check;

ALTER TABLE portfolio_inquiries
  ADD CONSTRAINT portfolio_inquiries_deal_status_check
  CHECK (deal_status IN (
    'NEW_LEAD',
    'SCOPE_REVIEW',
    'PROPOSAL_SENT',
    'PAYMENT_PENDING',
    'PAID',
    'DELIVERING',
    'COMPLETED',
    'INVALID_LEAD',
    'OPTED_OUT'
  ));
