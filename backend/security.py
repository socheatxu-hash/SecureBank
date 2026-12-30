import hashlib
import hmac
import secrets

def hash_secret(value):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", value.encode(), bytes.fromhex(salt), 310_000).hex()
    return salt + "$" + digest

def verify_secret(value, stored):
    salt, digest = stored.split("$")
    actual = hashlib.pbkdf2_hmac("sha256", value.encode(), bytes.fromhex(salt), 310_000).hex()
    return hmac.compare_digest(actual, digest)

def token():
    return secrets.token_urlsafe(32)

def fingerprint(value):
    return hashlib.sha256(value.encode()).hexdigest()
