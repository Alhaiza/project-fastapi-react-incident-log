from time import time
from datetime import date, datetime
from fastapi import Depends
from auth.auth_bearer import JWTBearer
from config.base import settings
import re
from Crypto.Cipher import AES
import base64
import hashlib
import bcrypt
from config.base import settings


def snake_to_camel(snake_str):
    components = snake_str.split('_')
    return components[0] + ''.join(x.capitalize() for x in components[1:])


def snake_to_camel_case(data):
    if isinstance(data, dict):
        result = {}
        for _key, _value in data.items():
            result[snake_to_camel(_key)] = _value
        return result
    elif isinstance(data, str):
        return snake_to_camel(data)

    return data


def to_camel_case(data):
    if isinstance(data, list):
        result = []
        for datum in data:
            result.append(snake_to_camel_case(datum))
        return result
    return snake_to_camel_case(data)


def replace_query_alias(query_string, all_query_alias):
    query_string = query_string.replace('“', '"').replace("”", '"')
    matches = [word for word in query_string.split() if 'QUERY_' in word]
    if matches:
        for match in matches:
            match = match.replace("(", "").replace(")", "")
            if match in all_query_alias:
                query_string = query_string.replace(match, f"({all_query_alias[match]})")
            else:
                raise Exception(f"There is no alias with name {match}")
    return query_string


def ignore_empty_array(dictionary):
    result = {}
    for key, value in dictionary.items():
        if isinstance(value, list) and not value:
            pass
        else:
            result[key] = value
    return result


def censor_email(email):
    parts = email.split('.')
    username = parts[0]
    domain = parts[-1]

    return f"{username[:2]}***.{domain}"


def get_execution_time(start_time) -> int:
    execution_time = int((time() - start_time) * 1000)
    return execution_time


def get_md5(string: str) -> str:
    return hashlib.md5(string.encode("utf-8")).hexdigest()


def date_converter(obj):
    """``json.dumps(default=...)`` handler for datetime/date objects.

    The Kafka producer serialises metadata dicts that may contain
    ``datetime`` values (e.g. ``createdAt``); ``json.dumps`` cannot encode
    them natively, so this turns them into ISO-8601 strings.
    """
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return str(obj)


def is_include_schema(tag, end_point):
    if tag in settings.ACTIVE_ROUTERS:
        if not settings.ACTIVE_ROUTERS[tag]:
            return True
        elif end_point in settings.ACTIVE_ROUTERS[tag]:
            return True
        return False
    return True

def mapper_user(users):
    map_user = {}
    for user in users:
        for _field in ["phone", "password", "email"]:
            if _field in user:
                user.pop(_field)
        map_user[user["_id"]] = user

    return map_user

def router_param_builder(tag, jwt=True):
    result = {
        "prefix": f"/{tag.replace('_', '/').replace('-', '_')}",
        "tags": [tag.replace("_", " ")],
    }

    if jwt:
        result["dependencies"] = [Depends(JWTBearer())] if settings.JWT_ACTIVE else None

    return result


def custom_router_param_builder(tags: list, prefix: str, jwt=True):
    result = {
        "prefix": prefix,
        "tags": tags,
    }
    if jwt:
        result["dependencies"] = [Depends(JWTBearer())] if settings.JWT_ACTIVE else None

    return result


def encrypt(password):
    password = password.encode('utf-8')
    hashed = bcrypt.hashpw(password, bcrypt.gensalt(10))
    return bytes.decode(hashed)


def to_base64(text):
    text_bytes = text.encode("utf-8")

    base64_bytes = base64.b64encode(text_bytes)
    base64_string = base64_bytes.decode("utf-8")

    return base64_string


def encrypt_aes(key, text):
    cipher = AES.new(key.encode(), AES.MODE_ECB)
    text = text.encode()
    while len(text) % 16 != 0:
        text += b' '
    encrypted_text = cipher.encrypt(text)
    return base64.b64encode(encrypted_text).decode()

def camel_to_snake_case(data):
    if isinstance(data, dict):
        result = {}
        for _key, _value in data.items():
            _key = re.sub(r'(?<!^)(?=[A-Z])', '_', _key).lower()
            result[_key] = _value
        return result
    elif isinstance(data, str):
        return re.sub(r'(?<!^)(?=[A-Z])', '_', data).lower()

    return data


def to_snake_case(data):
    if isinstance(data, list):
        result = []
        for datum in data:
            result.append(camel_to_snake_case(datum))
        return result
    return camel_to_snake_case(data)


def decode_base64(encoded_string):
    decoded_bytes = base64.b64decode(encoded_string)
    return decoded_bytes.decode('utf-8')

