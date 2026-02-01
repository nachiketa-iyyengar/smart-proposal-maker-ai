#!/usr/bin/env python3
"""Seed database with initial data.

Run with: python seed.py (from /app directory in container)
Or: docker compose exec backend python seed.py
"""

import asyncio
import sys
from pathlib import Path

# Ensure the current directory is in path
sys.path.insert(0, str(Path(__file__).parent))

# Now imports will work
from sqlalchemy import select

from app.core.security import get_password_hash
from app.models.database import AsyncSessionLocal, init_db
from app.models.models import Template, User, UserRole


async def seed_database():
    """Seed database with initial data."""
    # Initialize tables
    await init_db()
    
    async with AsyncSessionLocal() as session:
        # Create admin user if not exists
        result = await session.execute(select(User).where(User.email == "admin@example.com"))
        admin = result.scalar_one_or_none()
        
        if not admin:
            admin = User(
                email="admin@example.com",
                hashed_password=get_password_hash("password123"),
                full_name="System Administrator",
                role=UserRole.ADMIN,
                is_active=True,
            )
            session.add(admin)
            print("✓ Created admin user: admin@example.com / password123")
        else:
            print("✓ Admin user already exists")
        
        # Create default template if not exists
        result = await session.execute(select(Template).where(Template.is_default == True))
        default_template = result.scalar_one_or_none()
        
        if not default_template:
            template = Template(
                name="Global Best Practice Template",
                description="Default template based on consulting industry best practices",
                version="1.0",
                is_default=True,
                is_active=True,
                storage_path="templates/default.docx",
                original_filename="default.docx",
                file_size=0,
                structure={
                    "sections": [
                        {"id": "cover", "title": "Cover Page", "order": 1, "is_required": True},
                        {"id": "executive_summary", "title": "Executive Summary", "order": 2, "is_required": True},
                        {"id": "solution_overview", "title": "Solution Overview", "order": 3, "is_required": True},
                        {"id": "technical_architecture", "title": "Technical Architecture", "order": 4, "is_required": True, "condition": "has_requirement('technical')"},
                        {"id": "implementation_plan", "title": "Implementation Plan", "order": 5, "is_required": True},
                    ],
                    "variables": {},
                    "condition_rules": [],
                },
                created_by=None,
            )
            session.add(template)
            print("✓ Created default template")
        else:
            print("✓ Default template already exists")
        
        await session.commit()
        print("\n✅ Database seeded successfully!")


if __name__ == "__main__":
    asyncio.run(seed_database())
