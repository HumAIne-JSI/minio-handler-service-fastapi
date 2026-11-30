from minio import Minio
import logging
import requests
from xml.etree import ElementTree as ET

from exceptions import TokenExpiredError

logger = logging.getLogger("fastapi_humaine")


def get_minio_client(keycloak_jwt, sts_url, minio_url):
    """
    Exchanges a Keycloak JWT for temporary MinIO credentials and initializes a MinIO client.

    :param keycloak_jwt: The JWT obtained from Keycloak.
    :param sts_url: The MinIO STS URL for AssumeRoleWithWebIdentity (e.g., "http://<minio-host>:9001").
    :param minio_url: The MinIO URL to initialize the client (e.g., "http://<minio-host>:9000").
    :return: A configured MinIO client.
    :raises TokenExpiredError: When the JWT is expired or invalid (STS returns 401/403).
    """
    try:
        response = requests.post(
            sts_url,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            data={
                "Action": "AssumeRoleWithWebIdentity",
                "Version": "2011-06-15",
                "DurationSeconds": "86400",
                "WebIdentityToken": keycloak_jwt,
            },
            timeout=10,
        )
    except requests.RequestException as e:
        raise RuntimeError(f"STS API request failed: {e}") from e

    # Token expired or invalid – return clear message so API can respond with 401
    if response.status_code in (401, 403):
        raise TokenExpiredError(
            "Token expired or invalid. Please obtain a new token via POST /auth/auth."
        )

    if not response.ok:
        raise RuntimeError(f"STS API error ({response.status_code}): {response.text}")

    try:
        xml_response = ET.fromstring(response.content)
    except ET.ParseError as e:
        raise RuntimeError(f"Failed to parse STS response: {e}") from e

    namespace = {"sts": "https://sts.amazonaws.com/doc/2011-06-15/"}
    access_key = xml_response.find(".//sts:AccessKeyId", namespace)
    secret_key = xml_response.find(".//sts:SecretAccessKey", namespace)
    session_token = xml_response.find(".//sts:SessionToken", namespace)

    if not all(
        el is not None and getattr(el, "text", None)
        for el in (access_key, secret_key, session_token)
    ):
        raise RuntimeError("Missing credentials in STS response.")

    host = minio_url.replace("https://", "").replace("http://", "")
    minio_client = Minio(
        host,
        access_key=access_key.text,
        secret_key=secret_key.text,
        session_token=session_token.text,
        secure=True,
    )
    return minio_client, host




def upload_file(client, bucket_name, object_name, file_stream, content_type):
    """
    Upload a file to MinIO.
    :param client: MinIO client
    :param bucket_name: Bucket name
    :param object_name: Object name
    :param file_stream: File stream
    :param content_type: Content type
    :return:
    """
    
    # Reset file pointer to the start
    file_stream.seek(0)

    # Calculate file size
    file_stream.seek(0, 2)  # Move to the end of the stream to calculate size
    file_size = file_stream.tell()
    file_stream.seek(0)  # Reset pointer to the beginning

    if file_size == 0:
        raise ValueError("The file is empty or unreadable.")

    # Upload the file to MinIO
    client.put_object(
        bucket_name=bucket_name,
        object_name=object_name,
        data=file_stream,
        length=file_size,
        content_type=content_type
    )


