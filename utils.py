import secrets
import string
import hashlib

BASE62_CHARACTERS = string.digits + string.ascii_letters


def base62_encode(number: int) -> str:
    if number == 0:
        return BASE62_CHARACTERS[0]
    
    result = []
    base = len(BASE62_CHARACTERS)
    
    while number > 0:
        number, remainder = divmod(number, base)
        result.append(BASE62_CHARACTERS[remainder])
    
    return ''.join(reversed(result))


def generate_manage_token() -> str:
    return secrets.token_urlsafe(16)


def detect_device_type(user_agent: str) -> str:
    if not user_agent:
        return "Other"
    
    user_agent_lower = user_agent.lower()
    
    mobile_keywords = ['android', 'iphone', 'ipad', 'ipod', 'mobile', 'phone', 'webos', 'blackberry']
    tablet_keywords = ['ipad', 'tablet', 'kindle', 'playbook', 'sm-t']
    
    if any(keyword in user_agent_lower for keyword in tablet_keywords):
        return "Tablet"
    if any(keyword in user_agent_lower for keyword in mobile_keywords):
        return "Mobile"
    if 'desktop' in user_agent_lower or 'windows' in user_agent_lower or 'macintosh' in user_agent_lower or 'linux' in user_agent_lower:
        return "Desktop"
    
    return "Other"


def generate_user_identifier(ip: str, user_agent: str) -> str:
    combined = f"{ip}:{user_agent}"
    return hashlib.sha256(combined.encode()).hexdigest()[:16]
