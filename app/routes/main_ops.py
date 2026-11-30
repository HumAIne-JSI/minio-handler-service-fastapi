from fastapi import APIRouter, File, Form, UploadFile, HTTPException, Depends, Query, Body
from fastapi.responses import StreamingResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from minio.commonconfig import REPLACE, CopySource
from services.minio_client import get_minio_client, upload_file
from config import Config
from exceptions import TokenExpiredError
from datetime import timedelta
import logging
import sys
import re
from fastapi import Path

LOG = logging.getLogger(__name__)
LOG.setLevel(logging.DEBUG)
stream_handler = logging.StreamHandler(sys.stdout)
log_formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
stream_handler.setFormatter(log_formatter)
LOG.addHandler(stream_handler)

security = HTTPBearer()
router = APIRouter()

# ----- UPLOAD -----
@router.post("/upload")
async def upload_file_to_minio(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    bucket_name: str = Form(..., description="Target bucket name"),
    object_name: str = Form(..., description="Desired object key, e.g. 'folder/sub/file.csv'"),
    file: UploadFile = File(...)
):
    """
    Upload a file to MinIO under the specified bucket and object key.
    """
    LOG.info(f"Uploading file '{object_name}' to bucket '{bucket_name}'.")
    try:
        jwt_token = credentials.credentials
        client, minio_url = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        upload_file(client, bucket_name, object_name, file.file, file.content_type)
        return {"message": f"File '{object_name}' uploaded to bucket '{bucket_name}' in {minio_url}."}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----- LIST BUCKETS -----
@router.get("/buckets")
async def list_buckets(credentials: HTTPAuthorizationCredentials = Depends(security)):
    """
    List all buckets available to the authenticated user.
    """
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        buckets = client.list_buckets()
        bucket_list = [{"name": bucket.name, "creation_date": bucket.creation_date.isoformat()} for bucket in buckets]
        return {"buckets": bucket_list}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error listing buckets: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ----- LIST OBJECTS -----
@router.get("/objects/{bucket_name}")
async def list_objects(
    bucket_name: str,
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    List objects within a specified bucket.
    """
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        objects = client.list_objects(bucket_name)
        object_list = [{"name": obj.object_name, "size": obj.size} for obj in objects]
        return {"objects": object_list}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error listing objects in bucket '{bucket_name}': {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ----- GET OBJECT METADATA -----
@router.get("/metadata/{bucket_name}/{object_name:path}")
async def get_metadata(
    bucket_name: str,
    object_name: str = Path(..., description="Full object key, e.g. 'folder/sub/file.csv'"),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Retrieve metadata (system + custom) for the specified object key.
    """
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        stat = client.stat_object(bucket_name, object_name)
        custom = {k.replace('x-amz-meta-', ''): v for k, v in stat.metadata.items() if k.startswith('x-amz-meta-')}
        system = {k: v for k, v in stat.metadata.items() if not k.startswith('x-amz-meta-')}
        return {"metadata": {
            "object_name": stat.object_name,
            "size": stat.size,
            "content_type": stat.content_type,
            "last_modified": stat.last_modified.isoformat(),
            "custom_metadata": custom,
            "system_metadata": system
        }}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error retrieving metadata for '{object_name}': {e}")
        raise HTTPException(status_code=500, detail=str(e))



#------ ADD METADATA TO OBJECT -----
@router.patch("/update_metadata/{bucket_name}/{object_name:path}")
async def update_metadata(
    bucket_name: str,
    object_name: str = Path(..., description="Full object key to update metadata"),
    metadata: dict = Body(..., description="New metadata key/value pairs"),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Update metadata for an existing object(copies object onto itself).
    This operation copies the object onto itself with new metadata,
    using the 'REPLACE' directive to update the metadata.
    - In the Body, you can add the new metadata key-value pairs as a JSON object.
    - e.g.:{"acc":"0.9", "f1":"0.72", "model":"class regr1", "MODEL2":"knn"}
    """
    LOG.debug(f"update_metadata called with bucket={bucket_name}, object={object_name}, metadata={metadata}")
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        src = CopySource(bucket_name, object_name)
        client.copy_object(
            bucket_name, object_name, src,
            metadata=metadata, metadata_directive=REPLACE
        )
        return {"message": f"Metadata for '{object_name}' updated successfully."}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error updating metadata for '{object_name}': {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----- DOWNLOAD OBJECT -----
@router.get("/download/{bucket_name}/{object_name:path}")
async def download_object(
    bucket_name: str,
    object_name: str = Path(..., description="Full object key for download or provide the path as in folder1/sub2/object"),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Stream an object from MinIO for download.
    """
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        response = client.get_object(bucket_name, object_name)
        filename = object_name.split('/')[-1]
        return StreamingResponse(
            response, media_type="application/octet-stream",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error downloading '{object_name}': {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----- DELETE OBJECT -----
@router.delete("/delete/{bucket_name}/{object_name:path}")
async def delete_object(
    bucket_name: str,
    object_name: str = Path(..., description="Full object key to delete or provide the path folder1/sub2/obj"),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Remove an object from the specified bucket.

    Note: You cannot delete an entire folder, only objects inside the folders. You have to delete the folders manually from the MinIO UI.
    """
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        client.remove_object(bucket_name, object_name)
        return {"message": f"Deleted '{object_name}' from '{bucket_name}'."}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error deleting '{object_name}': {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/search/objects")
async def search_objects(
    bucket_name: str = Query(..., description="Bucket to search in"),
    prefix: str = Query("", description="Only look under this prefix (e.g. '1/results/')"),
    q: str = Query(None, description="Substring or regex to search in object names"),
    metadata_key: str = Query(None, description="Metadata key to filter on"),
    metadata_value: str = Query(None, description="Metadata value for filtering"),
    filter_type: str = Query("exact", description="Filter type: exact, contains, regex, range"),
    min_value: float = Query(None, description="Minimum value for range filtering"),
    max_value: float = Query(None, description="Maximum value for range filtering"),
    limit: int = Query(1000, description="Max results to return"),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Search objects under a given prefix (folder) by name and/or metadata.
    - `prefix`: folder to drill into (e.g. "1/results/"); empty = entire bucket
    - `q`: substring or regex to match against the object name
    
    Search objects in a bucket and filter by metadata key/value with different filtering options.
    
    Available filtering types:
    - `exact`: Matches exactly
    - `contains`: Substring match
    - `regex`: Uses a regular expression
    - `range`: For numerical metadata values (requires `min_value` and `max_value`)

    Note 1: You can search via metadata (e.g. choose filtering type + metadata key/value) or by object name (e.g. `q`), or both.
    You can skip the metadata filter by not providing `metadata_key` and `metadata_value` or the name filter by not providing `q`.

    Note 2: This method performs client-side filtering, which may be inefficient for large buckets.

    """
    try:
        jwt_token = credentials.credentials
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)

        # Walk all objects under that prefix, no matter how deep
        it = client.list_objects(
            bucket_name=bucket_name,
            prefix=prefix,
            recursive=True,
        )
        matches = []

        for obj in it:
            name = obj.object_name

            # 1) Optional name‐based filter
            if q:
                # simple substring match; use re.search(q, name) for regex
                if filter_type == "regex":
                    if not re.search(q, name):
                        continue
                elif filter_type == "contains":
                    if q not in name:
                        continue
                else:  # exact match
                    if name != q:
                        continue

            # 2) Optional metadata‐based filter (same as you already have)
            if metadata_key:
                stat = client.stat_object(bucket_name, name)
                meta = {k.lower().replace("x-amz-meta-", ""): v
                        for k, v in stat.metadata.items()}
                actual = meta.get(metadata_key.lower())
                if actual is None:
                    continue

                if filter_type == "range":
                    try:
                        val = float(actual)
                        if not (min_value <= val <= max_value):
                            continue
                    except ValueError:
                        continue
                elif filter_type == "exact" and actual != metadata_value:
                    continue
                elif filter_type == "contains" and metadata_value not in actual:
                    continue
                elif filter_type == "regex" and not re.search(metadata_value, actual):
                    continue

            matches.append(name)
            if len(matches) >= limit:
                break

        return {
            "bucket": bucket_name,
            "prefix": prefix,
            "query": q,
            "matches_count": len(matches),
            "matches": matches,
            "truncated": len(matches) >= limit,
        }

    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error searching objects in '{bucket_name}/{prefix}': {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ----- GENERATE PRESIGNED URL -----
@router.get("/presigned/{bucket_name}/{object_name:path}")
async def get_presigned_url(
    bucket_name: str,
    object_name: str = Path(..., description="Full object key, e.g. '1/results/2025-04-10/data.csv'"),
    expires: int = 3600,  # expires in seconds (default: 1 hour)
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    """
    Generate a presigned URL for secure, temporary access to an object.
    """
    try:
        jwt_token = credentials.credentials
        expires_delta = timedelta(seconds=expires)
        client, _ = get_minio_client(jwt_token, Config.STS_URL, Config.MINIO_URL)
        url = client.presigned_get_object(bucket_name, object_name, expires=expires_delta)
        return {"presigned_url": url}
    except TokenExpiredError:
        raise
    except Exception as e:
        LOG.error(f"Error generating presigned URL for '{object_name}': {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))