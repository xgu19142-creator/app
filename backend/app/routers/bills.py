from fastapi import APIRouter, UploadFile, File, HTTPException
from app.services.csv_parser import parse_alipay_csv
from app.services.wechat_parser import parse_wechat_excel

router = APIRouter()


def _parse(filename: str, content: bytes):
    name = (filename or "").lower()
    if name.endswith(".csv"):
        return parse_alipay_csv(content)
    if name.endswith(".xlsx") or name.endswith(".xls"):
        return parse_wechat_excel(content)
    raise HTTPException(status_code=400, detail="仅支持 CSV (支付宝) 或 XLSX (微信)")


@router.post("/parse")
async def parse_bill(file: UploadFile = File(...)):
    content = await file.read()
    try:
        records = _parse(file.filename, content)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"账单解析失败: {str(e)}")

    return {"records": records}
