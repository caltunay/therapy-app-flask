"""Pictures in S3. The files are private, so a page gets an address that works for one hour."""
from functools import lru_cache

import boto3

from therapy.config import AWS_ACCESS_KEY, AWS_REGION, AWS_SECRET_ACCESS_KEY

AWS_BUCKET = 'therapy-app-s3'


@lru_cache(maxsize=1)
def s3_client():
    return boto3.client('s3',
                    region_name=AWS_REGION,
                    aws_access_key_id=AWS_ACCESS_KEY,
                    aws_secret_access_key=AWS_SECRET_ACCESS_KEY
    )


def get_image_url(s3_key):
    """Generate a presigned URL for the S3 object"""
    url = s3_client().generate_presigned_url('get_object',
                                    Params={'Bucket': AWS_BUCKET, 'Key':s3_key},
                                    ExpiresIn=3600
    )

    return url
