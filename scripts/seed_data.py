#!/usr/bin/env python3
"""
Seed script to populate the database with dummy data for development.

Usage:
    cd buffalo_web
    source .venv/bin/activate
    python scripts/seed_data.py
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from datetime import datetime, timedelta, timezone
from uuid import uuid4
import random

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_maker, init_db
from app.models import User, Friendship, BuffaloEvent
from app.models.friendship import FriendshipStatus
from app.utils.security import hash_password


# Dummy users data
USERS_DATA = [
    {"email": "test@test.de", "display_name": "Test User", "dominant_hand": "right"},
    {"email": "pezzy@example.com", "display_name": "Pezzy", "dominant_hand": "left"},
    {"email": "benne@example.com", "display_name": "Benne", "dominant_hand": "right"},
    {"email": "maurice@example.com", "display_name": "Maurice", "dominant_hand": "right"},
    {"email": "lukas@example.com", "display_name": "Lukas", "dominant_hand": "left"},
    {"email": "olli@example.com", "display_name": "Olli", "dominant_hand": "right"},
    {"email": "basti@example.com", "display_name": "Basti", "dominant_hand": "right"},
    {"email": "hannah@example.com", "display_name": "Hannah Hill", "dominant_hand": "left"},
]

# Locations for buffalo events
LOCATIONS = [
    {"name": "The Local Pub", "lat": 40.7128, "lng": -74.0060},
    {"name": "Downtown Bar & Grill", "lat": 40.7580, "lng": -73.9855},
    {"name": "Riverside Tavern", "lat": 40.7489, "lng": -73.9680},
    {"name": "The Corner Brewery", "lat": 40.7282, "lng": -73.7949},
    {"name": "Sunset Lounge", "lat": 40.7614, "lng": -73.9776},
    {"name": None, "lat": None, "lng": None},  # Some without location
]


async def clear_existing_data(db: AsyncSession):
    """Clear all existing data from tables."""
    print("🗑️  Clearing existing data...")

    # Delete in order due to foreign key constraints
    await db.execute(select(BuffaloEvent).execution_options(synchronize_session="fetch"))
    result = await db.execute(select(BuffaloEvent))
    for event in result.scalars().all():
        await db.delete(event)

    result = await db.execute(select(Friendship))
    for friendship in result.scalars().all():
        await db.delete(friendship)

    result = await db.execute(select(User))
    for user in result.scalars().all():
        await db.delete(user)

    await db.commit()
    print("✅ Existing data cleared")


async def create_users(db: AsyncSession) -> list[User]:
    """Create dummy users."""
    print("👥 Creating users...")

    users = []
    password_hash = hash_password("testtest")  # Same password for all test users

    for user_data in USERS_DATA:
        user = User(
            email=user_data["email"],
            password_hash=password_hash,
            display_name=user_data["display_name"],
            dominant_hand=user_data["dominant_hand"],
            email_verified=True,
            is_active=True,
        )
        db.add(user)
        users.append(user)

    await db.flush()

    for user in users:
        print(f"   ✅ Created: {user.display_name} ({user.email})")

    return users


async def create_friendships(db: AsyncSession, users: list[User]):
    """Create friendships between users."""
    print("🤝 Creating friendships...")

    # Create a network of friends
    # Alice is friends with everyone
    # Bob, Charlie, Diana are friends with each other
    # Evan, Fiona, George, Hannah form another friend group

    friendships_to_create = [
        # Alice's friends (she's social!)
        (0, 1), (0, 2), (0, 3), (0, 4), (0, 5),
        # Bob's friends
        (1, 2), (1, 3),
        # Charlie's friends
        (2, 3),
        # Second friend group
        (4, 5), (4, 6), (4, 7),
        (5, 6), (5, 7),
        (6, 7),
    ]

    for idx1, idx2 in friendships_to_create:
        user1, user2 = users[idx1], users[idx2]
        # Sort user IDs to maintain consistency
        u1_id, u2_id = sorted([user1.id, user2.id])

        friendship = Friendship(
            user_id_1=u1_id,
            user_id_2=u2_id,
            requester_id=user1.id,
            status=FriendshipStatus.ACCEPTED.value,
            accepted_at=datetime.now(timezone.utc) - timedelta(days=random.randint(1, 30)),
        )
        db.add(friendship)
        print(f"   ✅ {user1.display_name} ↔ {user2.display_name}")

    # Add a pending friend request
    pending = Friendship(
        user_id_1=min(users[3].id, users[7].id),
        user_id_2=max(users[3].id, users[7].id),
        requester_id=users[7].id,
        status=FriendshipStatus.PENDING.value,
    )
    db.add(pending)
    print(f"   ⏳ {users[7].display_name} → {users[3].display_name} (pending)")

    await db.flush()


async def create_buffalo_events(db: AsyncSession, users: list[User]):
    """Create buffalo events between friends."""
    print("🦬 Creating Buffalo events...")

    # Get accepted friendships to ensure we only create events between friends
    result = await db.execute(
        select(Friendship).where(Friendship.status == FriendshipStatus.ACCEPTED.value)
    )
    friendships = result.scalars().all()

    # Create a mapping of user friendships
    friend_pairs = []
    for f in friendships:
        friend_pairs.append((f.user_id_1, f.user_id_2))
        friend_pairs.append((f.user_id_2, f.user_id_1))

    user_map = {u.id: u for u in users}

    # Create buffalo events spread over the last 30 days
    events_created = 0
    for reporter_id, victim_id in friend_pairs:
        # Random chance to create events (not all pairs will have events)
        num_events = random.choice([0, 0, 1, 1, 1, 2, 3])

        for _ in range(num_events):
            location = random.choice(LOCATIONS)
            days_ago = random.randint(0, 30)
            hours_ago = random.randint(0, 23)

            event = BuffaloEvent(
                victim_id=victim_id,
                reporter_id=reporter_id,
                latitude=location["lat"],
                longitude=location["lng"],
                location_name=location["name"],
                created_at=datetime.now(timezone.utc) - timedelta(days=days_ago, hours=hours_ago),
            )
            db.add(event)

            # Update user counts
            user_map[victim_id].buffalo_count += 1
            user_map[reporter_id].reports_count += 1

            events_created += 1

    await db.flush()
    print(f"   ✅ Created {events_created} Buffalo events")

    # Print user stats
    print("\n📊 User Stats:")
    for user in users:
        print(f"   {user.display_name}: {user.buffalo_count} buffalos, {user.reports_count} reports")


async def seed_database():
    """Main function to seed the database."""
    print("\n🌱 Starting database seed...\n")

    # Initialize database tables if needed
    await init_db()

    async with async_session_maker() as db:
        try:
            # Clear existing data
            await clear_existing_data(db)

            # Create seed data
            users = await create_users(db)
            await create_friendships(db, users)
            await create_buffalo_events(db, users)

            # Commit all changes
            await db.commit()

            print("\n✨ Database seeded successfully!")
            print("\n📝 Test credentials:")
            print("   Email: alice@example.com (or any user)")
            print("   Password: password123")
            print()

        except Exception as e:
            await db.rollback()
            print(f"\n❌ Error seeding database: {e}")
            raise


if __name__ == "__main__":
    asyncio.run(seed_database())
