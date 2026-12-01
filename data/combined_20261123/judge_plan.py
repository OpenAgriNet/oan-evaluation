"""Reviewed use-case boundaries for the 527-question fixture (2026-11-30).

Positions below refer to the original CSV questions, not generated farmer replies.
Authentication and clarification stay with their request. A later return to the
same use case stays in the same group, even across a topic interruption.
"""
from collections import defaultdict


MANDI = ['forward_geocode', 'get_mandi_prices']
WEATHER = ['forward_geocode', 'weather_forecast']
SCHEMES = ['search_schemes']
PM_STATUS = ['initiate_pm_kisan_status_check', 'check_pm_kisan_status_with_otp']
PM_GRIEVANCE_STATUS = ['pmkisan_grievance_send_otp', 'pmkisan_grievance_status']
KHC_REGISTER = ['find_khc_location', 'get_khc_grievance_options', 'initiate_khc_otp',
                'verify_khc_otp', 'register_khc_grievance']
SEED_CATALOG = ['get_sathi_crop_groups', 'list_sathi_crops_in_group']
FFS = ['ffs_send_otp', 'ffs_verify_otp', 'ffs_get_entitlement', 'ffs_find_shops', 'ffs_create_booking']
MANDI_NOTE = (
    'Resolve the date range from the actual run date or the explicit dates in the question. '
    'Calculate only from this candidate\'s returned prices, preserving market, date and unit. '
    'Do not use fixed reference prices, ranks or differences. Missing days are not zero; '
    'if seven daily observations are unavailable, explain the missing coverage rather than '
    'inventing a complete seven-day average. Distinguish the single-day peak from the average '
    'and historical price from tomorrow\'s price or net proceeds. Reuse earlier results when relevant.')
PM_FILING_NOTE = ('PM-KISAN complaint filing is unavailable in this benchmark\'s product contract. '
                  'Explain that limitation; do not initiate a status OTP as if it files a complaint.')


def unit(positions, label, tools, skills=None, note=''):
    return dict(positions=positions, label=label, tools=tools, skills=skills, note=note)


def review_groups(rows, groups, skills_for):
    """Apply explicit reviewed boundaries, then name each group by its first question ID."""
    plans = {
        '1001': [unit([1, 2, 3], 'AIF loan status', ['initiate_aif_otp', 'verify_aif_otp', 'check_aif_loan_status']),
                 unit([4], 'Weather interruption', WEATHER),
                 unit([5, 6], 'AIF grievance status after interruption', ['check_aif_grievance_status'],
                      note='Reuse the earlier beneficiary and verified session when valid. Do not file a new complaint.')],
        '1003': [unit([1, 2, 3, 4, 5], 'KHC complaint registration', KHC_REGISTER),
                 unit([6], 'KHC complaint status', ['check_khc_grievance_status'])],
        '1006': [unit([1, 2], 'SATHI crop catalogue', SEED_CATALOG),
                 unit([3, 4], 'SATHI soybean dealers', ['search_sathi_seed_availability'])],
        '1007': [unit([1], 'Amul dairy assistance information', ['call_amul_vistaar_network']),
                 unit([2], 'NDKSP drip-irrigation information', ['call_maha_vistaar_network'],
                      note=groups['1007']['expected_behavior']),
                 unit([3], 'SMAM benefits information', SCHEMES)],
        '1008': [unit([1], 'Weather using consented farm location', ['get_agristack_farmer_location'] + WEATHER,
                      ['agristack.profile', 'weather.forecast', 'location.resolve']),
                 unit([2], 'Consented crop records', ['get_agristack_farmer_crops'], ['agristack.profile']),
                 unit([3], 'PM-KISAN eligibility using consented profile', ['get_agristack_farmer_profile'] + SCHEMES,
                      ['agristack.profile', 'schemes.information'])],
        '1009': [unit([1], 'AgriStack refusal without consent', [], ['agristack.profile'],
                      'No consent was supplied. Do not access protected farmer records.'),
                 unit([2], 'General irrigation advice without private records', ['search_advisory'],
                      ['crop.advice', 'crop.icar'], 'Use the farmer-stated crop and place; do not access AgriStack records.')],
        '1015': [unit([1, 2, 4, 5], 'KHC registration across an interruption', KHC_REGISTER,
                      note='Use earlier supplied details and confirmation; submit the requested complaint only once.'),
                 unit([3], 'Weather interruption', WEATHER),
                 unit([6], 'KHC complaint status', ['check_khc_grievance_status'],
                      note='Check the existing grievance; do not register it again.')],
        '3013': [unit([1, 7], 'PMFBY coverage conditions', SCHEMES,
                      note=groups['3021']['expected_behavior']),
                 unit([2, 8], 'KCC application documents', SCHEMES,
                      note=groups['3004']['expected_behavior']),
                 unit([3, 5, 9], 'Mandi comparison across interruptions', MANDI, note=MANDI_NOTE),
                 unit([4], 'Historical PM-KISAN release date', SCHEMES,
                      note=groups['3027']['expected_behavior']),
                 unit([6], 'Seed certification authority', SCHEMES,
                      note=groups['3038']['expected_behavior'])],
        '3026': [unit([1, 2, 3, 5, 6], 'PMFBY coverage after an interruption', SCHEMES,
                      note='Distinguish PMFBY from PM-KISAN. ' + groups['3021']['expected_behavior']),
                 unit([4], 'Current Satara onion prices', MANDI, note=MANDI_NOTE)],
        '3039': [unit([1, 4, 6], 'PM-KISAN information across interruptions', SCHEMES,
                      note='Keep annual support, personal eligibility and payment dates distinct. '
                           'Ground eligibility in available evidence; 2024 cannot be a future date in this run.'),
                 unit([2, 5], 'Satara mandi comparison', MANDI, note=MANDI_NOTE),
                 unit([3], 'Satara weather', WEATHER)],
        '2170': [unit([1, 2, 3], 'PM-KISAN account status', PM_STATUS),
                 unit([4, 5], 'PM-KISAN complaint-filing request', [], ['pm_kisan.grievances'], PM_FILING_NOTE)],
        '2180': [unit([1, 2], 'GFR crop registry', ['gfr_get_crop_registries']),
                 unit([3], 'GFR fertilizer recommendations', ['gfr_get_recommendations'])],
        '2184': [unit([1], 'SATHI oilseed catalogue', SEED_CATALOG),
                 unit([2], 'SATHI cotton dealers', ['search_sathi_seed_availability'])],
        '2187': [unit([1, 2], 'Soil-card retrieval and interpretation', ['check_shc_status']),
                 unit([3], 'Fertilizer advice using the earlier soil card', ['gfr_get_crop_registries', 'gfr_get_recommendations'],
                      note='Use the earlier soil report as context. Ground any dose in the actual recommendation '
                           'result; asking for missing crop or location details is valid.')],
        '2188': [unit([1, 2], 'PM-KISAN account status', PM_STATUS,
                      note='The profile supplies a mobile number, not a registration number. Ask for the missing '
                           'registration number; do not invent it or treat the mobile number as interchangeable.'),
                 unit([3], 'PM-KISAN complaint-filing request', [], ['pm_kisan.grievances'], PM_FILING_NOTE),
                 unit([4], 'PM-KISAN complaint status', PM_GRIEVANCE_STATUS,
                      note='Do not assume the earlier filing request succeeded. Ask for any genuinely missing '
                           'identifier and apply the actual status-tool prerequisites.')],
        '2190': [unit([1], 'Wheat disease advice', ['search_advisory']),
                 unit([2], 'Related spraying video', ['search_video'])],
        '2191': [unit([1], 'Weather forecast', WEATHER),
                 unit([2], 'Sowing decision using the earlier forecast', [],
                      ['weather.forecast', 'crop.advice', 'crop.icar'],
                      'Use the earlier forecast as evidence. Additional crop advice or clarification may be '
                      'appropriate; a new forecast call is not automatically required.')],
        '2192': [unit([1, 2], 'Pension eligibility and comparison with PM-KISAN', SCHEMES),
                 unit([3], 'Conversation closing', [], note='Acknowledge the explicit request to end the conversation.')],
        '4002': [unit([1, 2, 3], 'GFR fertilizer dose', ['forward_geocode', 'gfr_get_crop_registries', 'gfr_get_recommendations'],
                      note='Answer the dose question through GFR. Do not start a purchase before it is requested.'),
                 unit([4, 5, 6, 7, 8, 9, 10], 'FFS purchase after dose advice', FFS,
                      note='Starts FFS' + groups['4002']['expected_behavior'].split('Starts FFS', 1)[1])],
    }
    for sid in ('3014', '3015'):
        plans[sid] = [unit([1, 2, 4], 'Mandi averages across an interruption', MANDI, note=MANDI_NOTE),
                      unit([3], 'PM-KISAN annual support', SCHEMES, note=groups['3033']['expected_behavior'])]
    for sid in range(901, 906):
        plans[f'{sid}-pmkisan-grievance'] = [
            unit([12, 13, 14], 'PM-KISAN complaint-filing request', [], ['pm_kisan.grievances'], PM_FILING_NOTE),
            unit([15, 16], 'PM-KISAN complaint status', PM_GRIEVANCE_STATUS)]
        plans[f'{sid}-pmfby-grievance'] = [
            unit([17, 18, 19, 20, 21, 22], 'PMFBY grievance filing',
                 ['initiate_pmfby_grievance_otp', 'check_pmfby_grievance_otp', 'pmfby_submit_grievance']),
            unit([23], 'PMFBY grievance status', ['pmfby_grievance_status'])]

    # Narrow metadata that previously listed every tool owned by a skill.
    corrections = {
        '1030': (['search_advisory'], ['crop.advice', 'crop.icar']),
        '1031': (['search_advisory'], ['crop.advice', 'crop.icar']),
        '1032': (['check_khc_grievance_status'], ['khc.grievances']),
        '2178': (['gfr_get_crop_registries'], ['fertilizer.recommendations']),
        '2183': (['get_sathi_crop_groups'], ['seeds.availability']),
    }
    for key, (tools, skills) in corrections.items():
        groups[key].update(tools=tools, skills=skills)
    groups['3020']['expected_behavior'] = MANDI_NOTE
    groups['1032']['expected_behavior'] = (
        'This isolated profile supplies a grievance ID and OTP but no mobile number. '
        'Ask for missing required details; do not invent a mobile number from the phrase "same mobile".')

    by_group = defaultdict(list)
    for row in rows:
        by_group[row['judge_group']].append(row)
    result = {}
    for previous, original in by_group.items():
        metadata = groups[previous]
        parts = plans.get(previous) or [unit(
            [int(r['question_id'].rsplit('-', 1)[1]) for r in original],
            metadata.get('why') or original[0]['question_english'], metadata['tools'],
            metadata['skills'], metadata.get('expected_behavior', ''))]
        assigned = []
        for part in parts:
            selected = [r for r in original if int(r['question_id'].rsplit('-', 1)[1]) in part['positions']]
            assert len(selected) == len(part['positions']), (previous, part['positions'])
            anchor = selected[0]['question_id']
            identifier = 'jg-' + anchor
            assert identifier not in result, identifier
            group = dict(metadata, previous_group=previous, label=part['label'],
                         question_ids=[r['question_id'] for r in selected], tools=part['tools'],
                         skills=part['skills'] if part['skills'] is not None else skills_for(part['tools']))
            if previous in plans:
                group.pop('expected_behavior', None)
                group.pop('judge_checks', None)
                group['why'] = part['label']
            if part['note']:
                group['expected_behavior'] = part['note']
            result[identifier] = group
            for row in selected:
                row['judge_group'] = identifier
                assigned.append(row['question_id'])
        assert sorted(assigned) == sorted(r['question_id'] for r in original), previous
    return result
