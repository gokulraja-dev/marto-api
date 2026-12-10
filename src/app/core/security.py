from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()

# Method to hash the given plain password
def hash_password(password: str) -> str:
    return password_hash.hash(password)

# Method to verify the given plain password and hashdd password
def verify_password(password: str, hashed_password: str) -> bool:
    return password_hash.verify(password, hashed_password)