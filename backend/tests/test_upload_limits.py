import pytest
from fastapi import HTTPException

from app.core.errors import check_upload_size


@pytest.mark.parametrize('limit', [12_000_000, 100 * 1024 * 1024])
def test_file_size_boundary(limit):
    check_upload_size(limit, limit, 'test')
    with pytest.raises(HTTPException) as error:
        check_upload_size(limit + 1, limit, 'test')
    assert error.value.status_code == 413
