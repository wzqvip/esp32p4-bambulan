// =====================================================================
//  CrowPanel Advanced 7" (ESP32-P4) 外壳桌面支架 / desk stand
//  参数化 OpenSCAD 模型 —— 先用卡尺量你的外壳, 再改下面的参数
//
//  坐标: X = 宽度(左右), Y = 深度(+Y 朝后), Z = 高度
//  打印方向: 底面朝下直接打印, 无需支撑
// =====================================================================

/* ---------- 要导出/预览的部件 ---------- */
// "onepiece" : 一体式支架 (两只脚 + 前后连接条, 中间镂空走线)
// "foot"     : 单只脚 (打印 2 个, 分开摆放)
// "preview"  : 一体式支架 + 半透明假外壳 (仅预览, 不要导出 STL)
part = "onepiece";

/* ---------- 外壳尺寸 (请用卡尺测量!) ---------- */
case_thickness = 24;    // 外壳前后总厚度 (mm) —— 猜测值
case_width     = 190;   // 外壳横向宽度 (mm) —— 猜测值, 仅用于预览
case_height    = 115;   // 外壳竖向高度 (mm) —— 猜测值, 仅用于预览

/* ---------- 卡槽 ---------- */
slot_clearance = 0.6;   // 卡槽相对外壳厚度的总余量 (mm)
lean_angle     = 18;    // 屏幕后仰角度, 相对竖直 (度), 建议 15~20
lip_height     = 10;    // 前挡唇高度, 从槽底量 (mm), 只挡住边框不挡显示区
back_height    = 55;    // 后靠背高度, 从槽底量 (mm), 约外壳高度的一半
case_lift      = 8;     // 槽底最低点离桌面高度 (mm); 底边有 USB-C 直插头时加大到 ~35

/* ---------- 结构 ---------- */
wall           = 4;     // 前挡唇厚度 (mm, >=3)
back_wall      = 5;     // 后靠背厚度 (mm, >=3)
floor_t        = 4;     // 槽底厚度 (mm)
base_t         = 4;     // 底板厚度 (mm)
front_ext      = 14;    // 底板在前挡唇前方伸出 (mm)
rear_ext       = 55;    // 底板在靠背顶点后方伸出 (mm) —— 越大越不容易向后翻
foot_width     = 45;    // 单只脚宽度 (X, mm)
stand_width    = 160;   // 一体式总宽 (mm, <=250 以适配 A1 热床); 中间空出走线
front_strip    = 10;    // 一体式: 前连接条深度 (mm)
rear_strip     = 30;    // 一体式: 后连接条深度 (mm)
cable_notch_w  = 14;    // 一体式: 后连接条中间的走线缺口宽度 (mm)
cable_notch_d  = 12;    // 一体式: 走线缺口深度 (mm)
round_r        = 1.5;   // 侧面轮廓圆角半径 (mm)

$fn = 48;

/* ---------- 派生几何 ---------- */
T  = case_thickness + slot_clearance;            // 槽宽
a  = lean_angle;
u  = [sin(a),  cos(a)];                          // 沿外壳平面向上(并向后)
n  = [cos(a), -sin(a)];                          // 垂直外壳平面, 指向后方
z0 = case_lift + T * sin(a);                     // 槽前下角 P 的高度
P  = [0, z0];
function pt(s, h) = P + s * n + h * u;           // 槽坐标 -> (y,z)

y_front = pt(-wall, -floor_t)[0] - front_ext;
y_rear  = pt(T + back_wall, back_height)[0] + rear_ext;

/* ---------- 侧面轮廓 (Y-Z 平面) ---------- */
module profile2d() {
    // 圆角: 先圆凸角, 再圆凹角
    offset(r = -round_r) offset(r = 2 * round_r) offset(r = -round_r)
    union() {
        // 卡槽 U 形 (前挡唇 + 槽底 + 后靠背)
        polygon([pt(-wall, -floor_t), pt(T + back_wall, -floor_t),
                 pt(T + back_wall, back_height), pt(T, back_height),
                 pt(T, 0), pt(0, 0), pt(0, lip_height), pt(-wall, lip_height)]);
        // 前方斜坡填充
        hull() {
            translate(pt(-wall, lip_height)) square(0.01);
            translate(pt(-wall, -floor_t))   square(0.01);
            translate([pt(-wall, -floor_t)[0], 0]) square(0.01);
            translate([y_front, 0])          square([0.01, base_t]);
        }
        // 槽底下方填充到桌面
        hull() {
            translate(pt(-wall, -floor_t))          square(0.01);
            translate(pt(T + back_wall, -floor_t))  square(0.01);
            translate([pt(-wall, -floor_t)[0], 0])  square(0.01);
            translate([pt(T + back_wall, -floor_t)[0], 0]) square(0.01);
        }
        // 后方三角加强 (同时增加配重)
        hull() {
            translate(pt(T + back_wall - 0.01, back_height - 0.01)) square(0.01);
            translate(pt(T + back_wall - 0.01, -floor_t)) square(0.01);
            translate([y_rear - 0.01, 0]) square([0.01, base_t]);
        }
        // 底板
        translate([y_front, 0]) square([y_rear - y_front, base_t]);
    }
}

// 把 2D 轮廓沿 X 拉伸 w 宽, 居中于 x0
module extrude_x(w, x0 = 0) {
    translate([x0 - w / 2, 0, 0])
        rotate([90, 0, 90]) linear_extrude(w) children();
}

module foot(x0 = 0) {
    extrude_x(foot_width, x0) profile2d();
}

module rounded_rect(size, r) {
    translate([r, r]) offset(r = r) square([size[0] - 2 * r, size[1] - 2 * r]);
}

module onepiece() {
    xf = stand_width / 2 - foot_width / 2;
    union() {
        foot(-xf);
        foot(xf);
        // 前连接条
        translate([-stand_width / 2, y_front, 0])
            linear_extrude(base_t)
                rounded_rect([stand_width, front_strip], round_r);
        // 后连接条 (中间带走线缺口)
        difference() {
            translate([-stand_width / 2, y_rear - rear_strip, 0])
                linear_extrude(base_t)
                    rounded_rect([stand_width, rear_strip], round_r);
            translate([-cable_notch_w / 2, y_rear - cable_notch_d, -1])
                linear_extrude(base_t + 2)
                    offset(r = 2) offset(delta = -2)
                        square([cable_notch_w, cable_notch_d + 5]);
        }
    }
}

// 半透明假外壳 (仅预览)
module dummy_case() {
    color([0.2, 0.4, 0.9, 0.35])
    translate([0, P[0], P[1]])
        rotate([-a, 0, 0])
            translate([-case_width / 2, slot_clearance / 2, 0])
                cube([case_width, case_thickness, case_height]);
    // 屏幕显示区示意 (约 154 x 86 mm, 居中)
    color([0.05, 0.05, 0.05, 0.6])
    translate([0, P[0], P[1]])
        rotate([-a, 0, 0])
            translate([-77, slot_clearance / 2 - 0.2, (case_height - 86) / 2])
                cube([154, 0.2, 86]);
}

if (part == "foot") {
    foot();
} else if (part == "onepiece") {
    onepiece();
} else if (part == "preview") {
    color("orange") onepiece();
    dummy_case();
}

echo(str("Stand depth (Y) = ", y_rear - y_front, " mm; slot width = ", T,
         " mm; P = ", P));
