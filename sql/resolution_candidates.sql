
CREATE OR REPLACE VIEW kb.resolution_candidates AS
SELECT
    raw_id,
    ticket_id,
    module,
    category,
    sub_category,
    subject,
    description,
    resolution,
    comments,
    ticket_status,
    source_file,

    CASE
        WHEN resolution IS NULL
            OR TRIM(resolution) = ''
            THEN 'missing'

        WHEN LOWER(TRIM(resolution)) IN (
            'resolved',
            'closed',
            'done',
            'completed',
            'issue resolved',
            'ticket closed',
            'pending closure',
            'fixed',
            'n/a',
            'na'
        )
            THEN 'generic'

        WHEN LENGTH(TRIM(resolution)) < 30
            THEN 'short_needs_review'

        ELSE 'candidate'

    END AS resolution_quality

FROM kb.raw_tickets

WHERE source_file ILIKE 'HRSupportData%'
AND is_test_ticket IS FALSE;
