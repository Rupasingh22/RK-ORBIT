from datetime import datetime, timezone
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import CloudAccount, CloudResource, Environment, ResourceRelationship
from app.services.providers.registry import get_provider_adapter


async def sync_cloud_account(db: AsyncSession, account: CloudAccount) -> dict:
    """Synchronize resources and relationships for a single cloud account."""
    adapter = get_provider_adapter(account.provider)
    now = datetime.now(timezone.utc)

    try:
        discovered = await adapter.discover_resources(account.credential_ref, account.default_region)
        relationships = await adapter.discover_relationships(discovered)
    except Exception as exc:
        account.last_sync_error = str(exc)
        account.status = "error"
        await db.flush()
        raise

    # Ensure environments exist
    env_rows = (
        await db.execute(
            select(Environment).where(
                Environment.tenant_id == account.tenant_id,
                Environment.cloud_account_id == account.id,
            )
        )
    ).scalars().all()
    env_map = {e.slug: e for e in env_rows}
    for slug in sorted({r.environment_slug for r in discovered}):
        if slug not in env_map:
            env = Environment(
                tenant_id=account.tenant_id,
                cloud_account_id=account.id,
                name=slug.capitalize(),
                slug=slug,
                is_production=slug == "prod",
                region=account.default_region,
            )
            db.add(env)
            await db.flush()
            env_map[slug] = env

    # Upsert resources
    existing_rows = (
        await db.execute(
            select(CloudResource).where(
                CloudResource.tenant_id == account.tenant_id,
                CloudResource.cloud_account_id == account.id,
            )
        )
    ).scalars().all()
    existing_map = {r.external_id: r for r in existing_rows}

    created = 0
    updated = 0
    ext_to_id: dict[str, str] = {}

    for item in discovered:
        env = env_map.get(item.environment_slug)
        if item.external_id in existing_map:
            res = existing_map[item.external_id]
            res.name = item.name
            res.provider = item.provider
            res.resource_type = item.resource_type
            res.service = item.service
            res.region = item.region
            res.status = item.status
            res.environment_slug = item.environment_slug
            res.environment_id = env.id if env else None
            res.cpu_util = item.cpu_util
            res.memory_util = item.memory_util
            res.monthly_cost_usd = item.monthly_cost_usd
            res.tags = item.tags
            res.metadata_json = item.metadata_json
            res.data_source = item.data_source
            res.last_synced_at = now
            updated += 1
        else:
            res = CloudResource(
                tenant_id=account.tenant_id,
                cloud_account_id=account.id,
                environment_id=env.id if env else None,
                external_id=item.external_id,
                name=item.name,
                provider=item.provider,
                resource_type=item.resource_type,
                service=item.service,
                region=item.region,
                status=item.status,
                environment_slug=item.environment_slug,
                cpu_util=item.cpu_util,
                memory_util=item.memory_util,
                monthly_cost_usd=item.monthly_cost_usd,
                tags=item.tags,
                metadata_json=item.metadata_json,
                data_source=item.data_source,
                last_synced_at=now,
            )
            db.add(res)
            await db.flush()
            created += 1
        ext_to_id[item.external_id] = res.id

    # Rebuild relationships for discovered resources
    resource_ids = list(ext_to_id.values())
    if resource_ids:
        await db.execute(
            delete(ResourceRelationship).where(
                ResourceRelationship.tenant_id == account.tenant_id,
                ResourceRelationship.source_resource_id.in_(resource_ids),
            )
        )
        for rel in relationships:
            src_id = ext_to_id.get(rel.source_external_id)
            dst_id = ext_to_id.get(rel.target_external_id)
            if src_id and dst_id:
                db.add(
                    ResourceRelationship(
                        tenant_id=account.tenant_id,
                        source_resource_id=src_id,
                        target_resource_id=dst_id,
                        relation_type=rel.relation_type,
                        discovery_method=rel.discovery_method,
                        confidence=rel.confidence,
                    )
                )

    account.last_synced_at = now
    account.last_sync_error = None
    account.status = "connected"
    await db.flush()

    return {
        "account_id": account.id,
        "provider": account.provider,
        "data_source": "synthetic" if account.provider == "synthetic" else account.provider,
        "created": created,
        "updated": updated,
        "relationships": len(relationships),
        "synced_at": now.isoformat(),
    }
