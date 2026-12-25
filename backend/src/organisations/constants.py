from enum import StrEnum


class OrganisationStatus(StrEnum):
    PENDING = "pending"
    INVITED = "invited"
    ACTIVE = "active"
    INACTIVE = "inactive"
    REJECTED = "rejected"


class MembershipStatus(StrEnum):
    ACTIVE = "active"
    INACTIVE = "inactive"
