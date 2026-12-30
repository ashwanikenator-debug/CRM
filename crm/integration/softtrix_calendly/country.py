"""Numbering-plan country is never asserted to be a person's location."""
import re
import phonenumbers
from babel import Locale

COUNTRIES = {str(name).casefold(): str(name) for code,name in Locale('en').territories.items() if len(code)==2 and code.isalpha()}
COUNTRIES.update({code.casefold():str(name) for code,name in Locale('en').territories.items() if len(code)==2 and code.isalpha()})

def identify(payload, mobile=None, verified_country=None):
    if verified_country:
        return str(verified_country), 'Existing country field', 'Existing field; not inferred'
    answers=payload.get('questions_and_answers') or []
    for qa in answers:
        question=qa.get('question','').lower()
        if 'country' in question and not any(word in question for word in ('phone','mobile','whatsapp','calling','code')):
            answer=qa.get('answer','').strip()
            if answer.casefold() in COUNTRIES:
                return COUNTRIES[answer.casefold()], 'Country', 'Self-reported country answer'
    candidates=[qa.get('answer','') for qa in answers if any(word in qa.get('question','').lower() for word in ('phone','mobile','whatsapp'))]
    candidates.extend([payload.get('text_reminder_number'),mobile])
    for raw in candidates:
        value=str(raw or '').strip().lstrip("'").strip()
        # Require international input; do not invent a default region from time zone/campaign.
        if not value.startswith('+') or not re.fullmatch(r'\+[\d\s().-]+',value):
            continue
        try:
            number=phonenumbers.parse(value,None)
            if not phonenumbers.is_valid_number(number):
                continue
            regions=[r for r in phonenumbers.region_codes_for_country_code(number.country_code)
                if r!='001' and phonenumbers.is_valid_number_for_region(number,r)]
            if len(regions)==1:
                return str(Locale('en').territories[regions[0]]), 'Phone country', 'Inferred from phone numbering plan; not residence or business location'
        except phonenumbers.NumberParseException:
            continue
    return 'Unavailable', 'Country', 'No explicit country or unambiguous valid international phone number'

def checks():
    sample=phonenumbers.format_number(phonenumbers.example_number_for_type("IN",phonenumbers.PhoneNumberType.MOBILE),phonenumbers.PhoneNumberFormat.E164)
    assert identify({},"'"+sample)[0]=='India'
    assert identify({},'+1')[0]=='Unavailable'
    assert identify({},'+1 800 555 0123')[0]=='Unavailable'
    assert identify({},sample.removeprefix('+91'))[0]=='Unavailable'
    assert identify({},'+91 123')[0]=='Unavailable'
    assert identify({})[0]=='Unavailable'
    assert identify({'tracking':{'utm_campaign':'au_jewellery_cro'},'timezone':'Australia/Sydney'})[0]=='Unavailable'
    p={'questions_and_answers':[{'question':'Which country are you based in?','answer':'Australia'}]}
    assert identify(p,sample)[:2]==('Australia','Country')
    print('PASS country: explicit priority, +91, shared +1 toll-free, invalid, national-only, missing, no campaign/timezone inference')
