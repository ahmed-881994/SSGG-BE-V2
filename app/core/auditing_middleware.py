import json
import re
import uuid
from typing import Optional

from fastapi import Request, Response
from fastapi.concurrency import iterate_in_threadpool

from app.config.logging_config import logger
from app.core.database import AsyncSessionLocal
from app.models.audit_model import Audit
from app.util.egy_time import get_egypt_time

# Endpoints to exclude from auditing
EXCLUDED_PATHS = {
    "/health",
    "/metrics",
    "/favicon.ico",
    "/docs",
    "/redoc",
    "/openapi.json"
}

# Methods to exclude from auditing
EXCLUDED_METHODS = {"OPTIONS", "HEAD"}

# Large read responses (attendance fan-out, etc.) — keep status/headers only.
MAX_AUDIT_RESPONSE_BYTES = 32_768

class AuditMiddleware:
    async def __call__(self, request: Request, call_next):
        """Middleware for auditing requests and responses"""
        # Prefer inbound request ID headers for cross-service correlation.
        request_id = (
            request.headers.get("x-request-id")
            or request.headers.get("x-correlation-id")
            or (request.state.request_id if hasattr(request.state, 'request_id') else None)
            or str(uuid.uuid4())
        )
        request.state.request_id = request_id
        # Skip auditing for excluded paths and methods
        if (request.url.path in EXCLUDED_PATHS or 
            request.method in EXCLUDED_METHODS):
            return await call_next(request)
        
        # Extract user ID from request (adjust based on your auth implementation)
        user_id, member_id = await self.get_user_id_from_request(request)

        # Skip auditing if no authenticated user (optional)
        # if not user_id:
        #     return await call_next(request)
        
        # Capture request data
        request_data = await self.capture_request_data(request)
        ip_address = request.client.host if request.client else None
        
        try:
            # Process the request
            response = await call_next(request)
            
            # Capture response data
            response_data = await self.capture_response_data(response)

            # Save audit record asynchronously (fire and forget)
            await self.save_audit_record(
                user_id=user_id,
                member_id=member_id,
                action=f"{request.method} {request.url.path}",
                request_data=request_data,
                response_data=response_data,
                ip_address=ip_address,
                request_id=request_id
            )
            response.headers["x-request-id"] = request_id
            return response
            
        except Exception as e:
            # Log the error in audit
            await self.save_audit_record(
                user_id=user_id,
                member_id=member_id,
                action=f"{request.method} {request.url.path}",
                request_data=request_data,
                response_data=f"ERROR: {str(e)}",
                ip_address=ip_address,
                request_id=request_id
            )
            raise


    async def get_user_id_from_request(self, request: Request) -> tuple[Optional[int], Optional[str]]:
        """Extract user ID from request - adjust based on your auth implementation"""
        try:
            return getattr(request.state, 'user_id', None), getattr(request.state, 'member_id', None)
        except Exception:
            return None, None


    async def capture_request_data(self, request: Request) -> str:
        """Capture relevant request data for auditing with sensitive data masking"""
        try:
            data = {
                "method": request.method,
                "url": str(request.url),
                "ip_address": request.client.host if request.client else None,
                "headers": dict(request.headers),
                "query_params": dict(request.query_params),
            }
            
            # Capture body for non-GET requests
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
                body = await request.body()
                if body:
                    try:
                        # Try to parse as JSON first
                        parsed_body = json.loads(body.decode())
                        # Mask sensitive fields in JSON
                        parsed_body = self.mask_sensitive_json_data(parsed_body)
                        data["body"] = parsed_body
                    except (json.JSONDecodeError, UnicodeDecodeError):
                        # Handle multipart/form-data and other formats
                        body_str = body.decode('utf-8', errors='ignore')
                        # Mask sensitive data in raw body
                        body_str = self.mask_sensitive_form_data(body_str)
                        data["body"] = body_str
                    
                    # Store body for endpoint to use
                    async def receive():
                        return {"type": "http.request", "body": body}
                    request._receive = receive
            
            # Remove/mask sensitive headers
            sensitive_headers = {"authorization", "cookie", "x-api-key", "x-auth-token"}
            data["headers"] = {
                k: "***MASKED***" if k.lower() in sensitive_headers else v
                for k, v in data["headers"].items()
            }
            
            return json.dumps(data, default=str)
            
        except Exception as e:
            logger.warning(f"Failed to capture request data: {str(e)}")
            return f"Error capturing request data: {str(e)}"


    # async def capture_response_data(self, response: Response) -> str:
    #     """Capture response metadata safely without consuming streaming bodies."""
    #     try:
    #         payload_to_store = None

    #         body = getattr(response, "body", None)
    #         if isinstance(body, (bytes, bytearray)):
    #             raw = bytes(body)
    #             payload_to_store = raw.decode("utf-8", errors="ignore")
    #             # if len(body) > MAX_AUDIT_PAYLOAD_BYTES:
    #             #     payload_to_store += f"... [TRUNCATED {len(body) - MAX_AUDIT_PAYLOAD_BYTES} bytes]"
    #         else:
    #             payload_to_store = "[streaming_or_unavailable_response_body]"

    #         data = {
    #             "payload": payload_to_store,
    #             "status_code": response.status_code,
    #             "headers": dict(response.headers),
    #         }
    #         return json.dumps(data, default=str, ensure_ascii=False)

    #     except Exception as e:
    #         logger.warning(f"Failed to capture response data - ", exc_info=True)
    #         return f"Error capturing response data: {str(e)}"
    async def capture_response_data(self, response: Response) -> str:
        """Capture relevant response data for auditing with sensitive data masking"""
        try:
            res_body = [section async for section in response.body_iterator]
            response.body_iterator = iterate_in_threadpool(iter(res_body))
            raw_bytes = b"".join(res_body) if res_body else b""
            payload_raw = raw_bytes.decode("utf-8", errors="ignore") if raw_bytes else None

            # Avoid json.loads + recursive mask + re-dumps on multi-MB payloads
            # (e.g. entity attendance with includeChildren).
            if len(raw_bytes) > MAX_AUDIT_RESPONSE_BYTES:
                payload_to_store = {
                    "_truncated": True,
                    "bytes": len(raw_bytes),
                    "preview": payload_raw[:512] if payload_raw else None,
                }
            elif payload_raw:
                try:
                    parsed_payload = json.loads(payload_raw)
                    payload_to_store = self.mask_sensitive_response_data(parsed_payload)
                except json.JSONDecodeError:
                    payload_to_store = self.mask_sensitive_text(payload_raw)
            else:
                payload_to_store = None

            data = {
                "payload": payload_to_store,
                "status_code": response.status_code,
                "headers": dict(response.headers),
            }

            return json.dumps(data, default=str, ensure_ascii=False)

        except Exception as e:
            logger.warning(f"Failed to capture response data - ", exc_info=True)
            return f"Error capturing response data: {str(e)}"


    def mask_sensitive_json_data(self, data):
        """Mask sensitive fields in JSON data"""
        if isinstance(data, dict):
            masked_data = {}
            for key, value in data.items():
                if key.lower() in ['password', 'passwd', 'pwd', 'oldpassword', 'newpassword', 'secret', 'token', 'key', 'auth']:
                    masked_data[key] = "***MASKED***"
                elif isinstance(value, (dict, list)):
                    masked_data[key] = self.mask_sensitive_json_data(value)
                else:
                    masked_data[key] = value
            return masked_data
        elif isinstance(data, list):
            return [self.mask_sensitive_json_data(item) for item in data]
        else:
            return data


    def mask_sensitive_form_data(self, body_str: str) -> str:
        """Mask sensitive data in multipart form data"""
        # Pattern to match form fields with sensitive names
        sensitive_patterns = [
            r'(name="password"[^-]*?\r?\n\r?\n)([^-\r\n]+)',
            r'(name="passwd"[^-]*?\r?\n\r?\n)([^-\r\n]+)',
            r'(name="pwd"[^-]*?\r?\n\r?\n)([^-\r\n]+)',
            r'(name="secret"[^-]*?\r?\n\r?\n)([^-\r\n]+)',
            r'(name="token"[^-]*?\r?\n\r?\n)([^-\r\n]+)',
            r'(name="key"[^-]*?\r?\n\r?\n)([^-\r\n]+)',
        ]
        
        masked_body = body_str
        for pattern in sensitive_patterns:
            masked_body = re.sub(pattern, r'\1***MASKED***', masked_body, flags=re.IGNORECASE)
        
        return masked_body

    def mask_sensitive_response_data(self, data):
        """Mask sensitive fields in response data"""
        if isinstance(data, dict):
            masked_data = {}
            for key, value in data.items():
                # Mask tokens and sensitive response fields
                if key.lower() in ['access_token', 'refresh_token', 'token', 'password', 'secret', 'key']:
                    masked_data[key] = "***MASKED***"
                elif isinstance(value, (dict, list)):
                    masked_data[key] = self.mask_sensitive_response_data(value)
                else:
                    masked_data[key] = value
            return masked_data
        elif isinstance(data, list):
            return [self.mask_sensitive_response_data(item) for item in data]
        else:
            return data


    def mask_sensitive_text(self, text: str) -> str:
        """Mask sensitive data in plain text"""
        # This is a fallback for non-JSON responses
        sensitive_keywords = ['password', 'token', 'secret', 'key', 'auth']
        
        for keyword in sensitive_keywords:
            # Simple pattern to mask values after sensitive keywords
            pattern = rf'({keyword}["\']?\s*[:=]\s*["\']?)([^"\',\s\n\r]+)'
            text = re.sub(pattern, r'\1***MASKED***', text, flags=re.IGNORECASE)
        
        return text

    async def save_audit_record(self,
        user_id: Optional[int],
        member_id: Optional[str],
        action: str,
        request_data: str,
        response_data: str,
        ip_address: Optional[str],
        request_id: str
    ):
        """Save audit record to database"""
        session = None
        try:
            async with AsyncSessionLocal() as session:
                audit_record = Audit() 
                audit_record.user_id = user_id
                audit_record.member_id = member_id
                audit_record.action = action
                audit_record.request_data = request_data
                audit_record.response_data = response_data
                try:
                    response_json = json.loads(response_data)
                    audit_record.status_code = response_json.get("status_code")
                except (json.JSONDecodeError, AttributeError):
                    audit_record.status_code = None
                audit_record.ip_address = ip_address
                audit_record.request_id = request_id
                audit_record.created_at = get_egypt_time()
                session.add(audit_record)
                await session.commit()
        except Exception as e:
            logger.error(f"Failed to save audit record - ", exc_info=True)
            if session is not None:
                try:
                    await session.rollback()
                except Exception:
                    logger.error("Failed to rollback session after audit save failure", exc_info=True)
                    pass
        finally:
            if session is not None:
                try:
                    await session.close()
                except Exception:
                    logger.error("Failed to close session after audit save", exc_info=True)
                    pass
            
auditing_middleware = AuditMiddleware()