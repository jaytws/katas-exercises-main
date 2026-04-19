"""Authentication and user management for Streamlit app."""

import hashlib
import logging
from typing import Optional, Tuple

from ..db import DatabaseManager
from ..rag.models import User

logger = logging.getLogger(__name__)


def hash_password(username: str, password: str) -> str:
    """
    Hash a password using SHA-256 with username as salt.

    Args:
        username: Username (used as salt)
        password: Plain text password

    Returns:
        Hex-encoded SHA-256 hash
    """
    salted = (password + username).encode()
    return hashlib.sha256(salted).hexdigest()


def create_user(
    username: str,
    email: str,
    password: str,
    preferences: dict,
) -> Tuple[bool, str]:
    """
    Create a new user account.

    Args:
        username: Unique username
        email: User email
        password: Plain text password (will be hashed)
        preferences: Travel preferences dict

    Returns:
        (True, str(user_id)) on success
        (False, error_message) on failure
    """
    try:
        with DatabaseManager() as db:
            # Check if username or email already exists
            existing = db.query(User).filter(
                (User.username == username) | (User.email == email)
            ).first()

            if existing:
                return False, "Username or email already exists"

            # Create new user
            password_hash = hash_password(username, password)
            user = User(
                username=username,
                email=email,
                password_hash=password_hash,
                preferences=preferences,
            )
            db.add(user)
            db.commit()

            logger.info(f"[Auth] Created new user: {username}")
            return True, str(user.id)

    except Exception as e:
        logger.error(f"[Auth] Failed to create user: {str(e)}")
        return False, f"Error creating account: {str(e)}"


def authenticate_user(
    username: str,
    password: str,
) -> Tuple[bool, Optional[dict]]:
    """
    Authenticate a user by username and password.

    Args:
        username: Username
        password: Plain text password

    Returns:
        (True, user_dict) on success
        (False, None) on failure

        user_dict keys: id (str), username, email, preferences
    """
    try:
        with DatabaseManager() as db:
            user = db.query(User).filter(User.username == username).first()

            if not user:
                logger.warning(f"[Auth] Login attempt with non-existent user: {username}")
                return False, None

            # Verify password
            password_hash = hash_password(username, password)
            if user.password_hash != password_hash:
                logger.warning(f"[Auth] Failed login for user: {username}")
                return False, None

            logger.info(f"[Auth] Successful login: {username}")
            return True, {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "preferences": user.preferences or {},
            }

    except Exception as e:
        logger.error(f"[Auth] Authentication error: {str(e)}")
        return False, None


def get_user_by_id(user_id: str) -> Optional[dict]:
    """
    Retrieve a user by ID.

    Args:
        user_id: User ID (string)

    Returns:
        user_dict or None if not found
    """
    try:
        with DatabaseManager() as db:
            user = db.query(User).filter(User.id == int(user_id)).first()

            if not user:
                return None

            return {
                "id": str(user.id),
                "username": user.username,
                "email": user.email,
                "preferences": user.preferences or {},
            }

    except Exception as e:
        logger.error(f"[Auth] Failed to retrieve user {user_id}: {str(e)}")
        return None


def update_preferences(user_id: str, preferences: dict) -> bool:
    """
    Update a user's travel preferences.

    Args:
        user_id: User ID (string)
        preferences: New preferences dict

    Returns:
        True on success, False on failure
    """
    try:
        with DatabaseManager() as db:
            user = db.query(User).filter(User.id == int(user_id)).first()

            if not user:
                return False

            user.preferences = preferences
            db.commit()

            logger.info(f"[Auth] Updated preferences for user {user_id}")
            return True

    except Exception as e:
        logger.error(f"[Auth] Failed to update preferences: {str(e)}")
        return False
