from dataclasses import *

from ..utils.class_base import baseclass_clonable

COLORS = {
    "head": "#00A7E780",
    "torso": "#00E77280",
    "limbs": "#E7001980",
    "hands": "#78E70080",
    "left hand": "#78E70080",
    "right hand": "#78E70080",
    "feet": "#78E70080",
    "arms": "#E7001980",
    "legs": "#E7001980",
}
SIZE = {
    "head": 3,
    "torso": 3,
    "limbs": 3,
    "hands": 2,
    "left hand": 2,
    "right hand": 2,
    "feet": 2,
    "arms": 3,
    "legs": 3,
}


@dataclass
class ik_definition(baseclass_clonable):
    controlled_bone_name: str = ""  # input via button

    body_part_name: str = ""
    body_subset: str = ""
    IKCTRL_parent_var_name: str = ""
    control_radius: float = 0.4
    body_part: str = ""  # torso. hands, limbs, etc

    radius_bone_var_name: str = ""
    chain_length: int = 1
    bone_locks: str = ""
    completed_set: bool = False

    is_base_bone = False
    is_root_bone = False

    is_body: bool = True
    is_penis: bool = False
    is_pussy: bool = False
    is_chain: bool = False

    has_rotationbone: bool = False

    def isBaseBone(self):
        self.is_base_bone = True
        return self

    def isPenis(self):
        self.is_body = False
        self.is_penis = True
        self.is_pussy = False
        self.is_chain = False

        return self

    def isChain(self):
        self.is_body = False
        self.is_penis = False
        self.is_pussy = False
        self.is_chain = True

        return self

    def isPussy(self):
        self.is_body = False
        self.is_penis = False
        self.is_pussy = True
        self.is_chain = False

        return self

    def get_color(self):
        global COLORS
        if self.body_subset in COLORS:
            return COLORS[self.body_subset]

        if self.body_part in COLORS:
            return COLORS[self.body_part]

        return "#00000088"

    def get_size(self):
        global SIZE
        if self.body_subset in SIZE:
            return SIZE[self.body_subset]

        if self.body_part in SIZE:
            return SIZE[self.body_part]

        return 2

    def set_values(
        self,
        body_part_name,
        IKCTRL_parent_bone_var_name,
        conbtrol_radius_bone_var_name,
        bone_locks,
        control_radius,
        body_part,
        body_subset=None,
    ):
        self.IKCTRL_parent_var_name = IKCTRL_parent_bone_var_name
        self.control_radius = control_radius
        self.body_part = body_part
        self.body_subset = body_subset
        self.radius_bone_var_name = conbtrol_radius_bone_var_name
        self.body_part_name = body_part_name
        self.bone_locks = bone_locks

        return self

    def has_rotation_bone(self):
        self.has_rotationbone = True
        return self

    def get_inside_distance(self):
        bone_length = self.control_radius
        return bone_length * 1.2

    def get_outside_distance(self):
        bone_length = self.control_radius
        return bone_length * 0.2

    def to_dict(self):
        return asdict(self)


@dataclass
class chain_bone_definition:
    chain_start: ik_definition
    chain_middle: ik_definition
    chain_end: ik_definition

    def init_chain(self, identifier=""):
        # Tail / chain
        self.chain_start = (
            ik_definition()
            .set_values(f"Chain/tail/tentacle {identifier} -  start","chain_start","chain_start","",0.7,"chain/tail","",)
            .isBaseBone().isChain().has_rotation_bone()
        )  # fmt: skip
        self.chain_middle = (
            ik_definition()
            .set_values(f"Chain/tail/tentacle {identifier} - middle","chain_start","chain_start","",0.7,"chain/tail","",) 
            .isChain().has_rotation_bone()
        )  # fmt: skip
        self.chain_end = (
            ik_definition()
            .set_values(f"Chain/tail/tentacle {identifier} - end","chain_middle","chain_middle","",0.7,"chain/tail","",)
            .isChain().has_rotation_bone()
        )  # fmt: skip


@dataclass
class head_bone_definition:
    head: ik_definition
    neck: ik_definition

    jaw: ik_definition
    left_eye: ik_definition
    right_eye: ik_definition

    def init_head(self):
        # Head
        self.head = (
            ik_definition()
            .set_values("Head", "neck", "neck", "", 0.30, "head")
            .has_rotation_bone()
        )  # fmt: skip
        self.neck = (
            ik_definition()
            .set_values("Neck", "upper_chest", "upper_chest", "", 0.3, "head")
            .has_rotation_bone()
        )  # fmt: skip
        self.jaw = (
            ik_definition()
            .set_values("Jaw", "head", "head", "", 0.30, "head")
        )  # fmt: skip
        self.left_eye = (
            ik_definition()
            .set_values("Left eye", "head", "head", "", 100, "head")
            )  # fmt: skip
        self.right_eye = (
            ik_definition()
            .set_values("Right eye", "head", "head", "", 100, "head")
            )  # fmt: skip


@dataclass
class arms_hands_bone_definition:
    left_shoulder: ik_definition
    left_elbow: ik_definition
    left_wrist: ik_definition
    left_hand: ik_definition

    right_shoulder: ik_definition
    right_elbow: ik_definition
    right_wrist: ik_definition
    right_hand: ik_definition

    left_thumb: ik_definition
    left_index: ik_definition
    left_middle: ik_definition
    left_ring: ik_definition
    left_pinky: ik_definition

    right_thumb: ik_definition
    right_index: ik_definition
    right_middle: ik_definition
    right_ring: ik_definition
    right_pinky: ik_definition

    def init_arms_hands(self, identifier: str = ""):
        # Limbs - Arm
        self.left_shoulder = ik_definition().set_values(
            f"Left shoulder {identifier}", "upper_chest", "upper_chest", "", 0.3, "limbs", "arms"
        )  # fmt: skip
        self.left_elbow = ik_definition().set_values(
            f"Left elbow {identifier}", "upper_chest", "upper_chest", "XZ", 0.7, "limbs", "arms"
        )  # fmt: skip
        self.left_wrist = ik_definition().set_values(
            f"Left wrist {identifier}", "upper_chest", "left_elbow", "XZ", 0.7, "limbs", "arms"
        )  # fmt: skip

        # Limbs - Arm
        self.right_shoulder = ik_definition().set_values(
            f"Right shoulder {identifier}", "upper_chest", "upper_chest", "", 0.3, "limbs", "arms"
        )  # fmt: skip
        self.right_elbow = ik_definition().set_values(
            f"Right elbow {identifier}", "upper_chest", "upper_chest", "XZ", 0.7, "limbs", "arms"
        )  # fmt: skip
        self.right_wrist = ik_definition().set_values(
            f"Right wrist {identifier}", "upper_chest", "right_elbow", "XZ", 0.7, "limbs", "arms"
        )  # fmt: skip

        # Fingers
        self.left_hand = ik_definition().set_values(
            f"Left hand {identifier}", "left_wrist", "left_wrist", "", 0.2, "limbs", "left hand"
        )  # fmt: skip
        self.left_thumb = ik_definition().set_values(
            f"Left thumb {identifier}", "left_hand", "left_hand", "YZ", 0.1, "limbs", "left hand"
        )  # fmt: skip
        self.left_index = ik_definition().set_values(
            f"Left index finger {identifier}","left_hand","left_hand","YZ",0.1, "limbs","left hand",
        )  # fmt: skip
        self.left_middle = ik_definition().set_values(
            f"Left middle finger {identifier}","left_hand","left_hand","YZ", 0.1,"limbs","left hand",
        )  # fmt: skip
        self.left_ring = ik_definition().set_values(
            f"Left ring finger {identifier}","left_hand","left_hand","YZ",0.1, "limbs","left hand",
        )  # fmt: skip
        self.left_pinky = ik_definition().set_values(
            f"Left pinky {identifier}", "left_hand", "left_hand", "YZ", 0.1, "limbs", "left hand"
        )  # fmt: skip
        # Fingers
        self.right_hand = ik_definition().set_values(
            f"Right hand {identifier}", "left_wrist", "left_wrist", "", 0.2, "limbs", "right hand"
        )  # fmt: skip
        self.right_thumb = ik_definition().set_values(
            f"Right thumb {identifier}", "right_hand", "right_hand", "YZ", 0.1, "limbs", "right hand"
        )  # fmt: skip
        self.right_index = ik_definition().set_values(
            f"Right index finger {identifier}","right_hand","right_hand","YZ",0.1,"limbs", "right hand",
        )  # fmt: skip
        self.right_middle = ik_definition().set_values(
            f"Right middle finger {identifier}","right_hand","right_hand","YZ", 0.1,"limbs", "right hand",
        )  # fmt: skip
        self.right_ring = ik_definition().set_values(
            f"Right ring finger {identifier}","right_hand","right_hand","YZ", 0.1,"limbs", "right hand",
        )  # fmt: skip
        self.right_pinky = ik_definition().set_values(
            f"Right pinky {identifier}", "right_hand", "right_hand", "YZ", 0.1, "limbs", "right hand"
        )  # fmt: skip


@dataclass
class torso_bone_definition:
    upper_chest: ik_definition
    left_pectoral: ik_definition
    right_pectoral: ik_definition
    hip: ik_definition

    def init_torso(self):
        self.upper_chest = ik_definition().set_values(
            "Chest", "hip", "hip", "", 0.7, "torso"
        )  # fmt: skip

        # Torso
        self.upper_chest = (
            ik_definition()
            .set_values("Chest", "hip", "hip", "", 0.7, "torso")
            .has_rotation_bone()
        )  # fmt: skip
        self.left_pectoral = (
            ik_definition()
            .set_values("Left pectoral", "upper_chest", "upper_chest", "", 0.3, "torso")
            .has_rotation_bone()
        )  # fmt: skip
        self.right_pectoral = (
            ik_definition()
            .set_values("Right pectoral", "upper_chest", "upper_chest", "", 0.3, "torso")
            .has_rotation_bone()
        )  # fmt: skip
        self.hip = (
            ik_definition()
            .set_values("Hip", "hip", "hip", "", 0.5, "torso")
            .isBaseBone().has_rotation_bone()
        )  # fmt: skip


@dataclass
class legs_feet_bone_definition:
    left_knee: ik_definition
    left_ankle: ik_definition
    right_knee: ik_definition
    right_ankle: ik_definition

    def init_legs_feet(self):
        # Limbs - Legs
        self.left_knee = ik_definition().set_values(
            "Left knee", "hip", "hip", "XZ", 0.7, "limbs", "legs"
        )  # fmt: skip
        self.left_ankle = ik_definition().set_values(
            "Left ankle", "hip", "left_knee", "YZ", 0.7, "limbs", "legs"
        )  # fmt: skip
        self.right_knee = ik_definition().set_values(
            "Right knee", "hip", "hip", "XZ", 0.7, "limbs", "legs"
        )  # fmt: skip
        self.right_ankle = ik_definition().set_values(
            "Left ankle", "hip", "right_knee", "YZ", 0.7, "limbs", "legs"
        )  # fmt: skip


@dataclass
class penis_bone_definition:
    penis_base: ik_definition
    penis_balls: ik_definition
    penis_right_ball: ik_definition
    penis_left_ball: ik_definition
    penis_shaft_middle: ik_definition
    penis_shaft_tip: ik_definition
    penis_foreskin: ik_definition

    def init_penis(self):
        # Penis
        self.penis_base = (
            ik_definition()
            .set_values("Penis base", "penis_base", "penis_base", "", 0.1, "genitalia", "penis")
            .isBaseBone().isPenis()
        )  # fmt: skip
        self.penis_balls = (
            ik_definition()
            .set_values("Scrotum", "penis_base", "penis_base", "", 0.1, "genitalia", "penis")
            .isPenis().has_rotation_bone()
        )  # fmt: skip
        self.penis_left_ball = (
            ik_definition()
            .set_values("Left testicle", "penis_balls","penis_balls", "",0.1, "genitalia", "penis",)
            .isPenis()
        )  # fmt: skip
        self.penis_right_ball = (
            ik_definition()
            .set_values("Right testicle","penis_balls","penis_balls","",0.1, "genitalia", "penis",)
            .isPenis()
        )  # fmt: skip
        self.penis_shaft_middle = (
            ik_definition()
            .set_values( "Shaft middle knee","penis_base","penis_base", "", 0.1,"genitalia","penis",)
            .isPenis().has_rotation_bone()
        )  # fmt: skip
        self.penis_shaft_tip = (
            ik_definition()
            .set_values("Penis tip","penis_shaft_middle","penis_shaft_middle","", 0.1, "genitalia","penis",)
            .isPenis().has_rotation_bone()
        )  # fmt: skip
        self.penis_foreskin = (
            ik_definition()
            .set_values("Foreskin", "penis_base", "penis_base", "", 0.1, "genitalia", "penis")
            .isPenis()
        )  # fmt: skip


@dataclass
class pussy_bone_definition:
    pussy_clitoris: ik_definition
    pussy_right_labia_majora: ik_definition
    pussy_left_labia_majora: ik_definition
    pussy_right_labia_minora: ik_definition
    pussy_left_labia_minora: ik_definition

    def init_pussy(self):
        # Pussy

        self.pussy_clitoris = (
            ik_definition()
            .set_values("Clitoris","pussy_clitoris", "pussy_clitoris","", 0.1,"genitalia","pussy",)
            .isPussy()
        )  # fmt: skip
        self.pussy_right_labia_majora = (
            ik_definition()
            .set_values("Right labia majora","pussy_clitoris", "pussy_clitoris","",0.1,"genitalia","pussy",)
            .isPussy()
        )  # fmt: skip
        self.pussy_left_labia_majora = (
            ik_definition()
            .set_values("Left labia majora", "pussy_clitoris", "pussy_clitoris", "",0.1, "genitalia", "pussy",)
            .isPussy()
        )  # fmt: skip
        self.pussy_right_labia_minora = (
            ik_definition()
            .set_values("Right labia minora","pussy_clitoris","pussy_clitoris","",  0.1,"genitalia","pussy", )
            .isPussy()
        )  # fmt: skip
        self.pussy_left_labia_minora = (
            ik_definition()
            .set_values("Left labia minora","pussy_clitoris", "pussy_clitoris","", 0.1, "genitalia", "pussy",)
            .isPussy()
        )  # fmt: skip
