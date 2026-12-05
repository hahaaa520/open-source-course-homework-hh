"""课程演示身份与服务端授权；前端隐藏按钮不能替代这些检查。"""

from dataclasses import dataclass
from fastapi import Header
from .schemas import BusinessError


@dataclass(frozen=True)
class User:
    """描述一个合成身份及其组织、角色和数据范围。"""

    id: str
    name: str
    role: str
    org_id: str
    scope: str
    active: bool = True


USERS = {
    "platform": User("platform", "平台值班员", "平台管理员", "platform", "组织配置"),
    "orgAdmin": User("orgAdmin", "顾明岚", "组织管理员", "org_qingyuan", "A 区"),
    "inspector": User("inspector", "林亦舟", "风场巡检员", "org_qingyuan", "A 区"),
    "planner": User("planner", "唐映秋", "检修计划员", "org_qingyuan", "A 区"),
    "safety": User("safety", "傅景", "作业安全经理", "org_qingyuan", "A 区"),
    "dispatcher": User("dispatcher", "叶书", "电站值班长", "org_qingyuan", "A 区"),
    "otherInspector": User("otherInspector", "外部测试员", "风场巡检员", "org_other", "其他"),
}


def current_user(x_user_id: str = Header(default="", alias="X-User-Id")) -> User:
    """从请求头解析合成身份；缺失、未知或停用身份均拒绝访问。"""

    user = USERS.get(x_user_id)
    if user is None or not user.active:
        raise BusinessError("UNAUTHENTICATED", "请提供有效的 X-User-Id 演示身份。", 401)
    return user


def require_business_user(user: User) -> None:
    """阻止平台管理员读取业务正文；管理权限不自动等于业务权限。"""

    if user.role == "平台管理员":
        raise BusinessError("PERMISSION_DENIED", "平台管理员默认不能读取组织业务正文。", 403)


def require_org(user: User, org_id: str) -> None:
    """同时校验身份组织和请求组织；跨租户请求在检索前被阻止。"""

    if user.org_id != org_id:
        raise BusinessError("TENANT_MISMATCH", "请求组织与当前身份不一致，已阻止访问。", 403)


def require_reviewer(user: User) -> None:
    """只有组织管理员、巡检员和安全经理可确认或退回课程草稿。"""

    require_business_user(user)
    if user.id not in {"orgAdmin", "inspector", "safety"}:
        raise BusinessError("PERMISSION_DENIED", "当前角色没有业务复核权限。", 403)
