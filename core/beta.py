from hashlib import sha256


def invite_digest(code):
    return sha256(code.encode("utf-8")).hexdigest()
