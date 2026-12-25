from enum import StrEnum

NAME_MAX_LENGTH = 120
# Goes up when the saved form changes. Old templates must still load then
SCHEMA_VERSION = 1


class ReadyMadeCode(StrEnum):
    """Templates by Verviq. The codes are the same as those of a campaign."""

    CAMPUS = "campus"
    LATERAL = "lateral"
    SALES = "sales"


# A first title and description for each one. HR changes them for their own job
READY_MADE_JOBS = {
    ReadyMadeCode.CAMPUS: (
        "Graduate software developer",
        (
            "You join a development team after your studies and learn on real projects. You "
            "write and test code, work with databases and explain your work to the team."
        ),
    ),
    ReadyMadeCode.LATERAL: (
        "Software developer",
        (
            "You build and maintain web applications together with an experienced team. You "
            "design solutions, review code and take responsibility for what you deliver."
        ),
    ),
    ReadyMadeCode.SALES: (
        "Sales executive",
        (
            "You find new customers and look after the ones we have. You listen to what they "
            "need, present our offer clearly and agree on the next steps."
        ),
    ),
}


class AuditAction(StrEnum):
    DIRECT_INTERVIEW_PREPARED = "campaign.direct_interview_prepared"
    TEMPLATE_SAVED = "template.saved"
    TEMPLATE_RENAMED = "template.renamed"
    TEMPLATE_DELETED = "template.deleted"
    JOB_ADDED_FROM_TEMPLATE = "campaign.job_added_from_template"
    JOB_DUPLICATED = "campaign.job_duplicated"


class TemplateMessage:
    NO_INTERVIEW = "This template has no AI interview. Choose another one."
    LISTED = "Templates fetched successfully."
    FETCHED = "Template fetched successfully."
    SAVED = "Job saved as a template."
    RENAMED = "Template renamed successfully."
    DELETED = "Template deleted successfully."
    JOB_ADDED = "Job added from the template. Check it and approve each part."
    JOB_DUPLICATED = "Job duplicated. Check it and approve each part."

    NOT_READABLE = "This template can no longer be used. Please save the job again."
    NOT_READY = "Finish and approve this job first. Then you can save it as a template."
