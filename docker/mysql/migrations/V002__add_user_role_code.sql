USE `contractmind`;

ALTER TABLE sys_user
ADD COLUMN role_code VARCHAR(32) NOT NULL DEFAULT 'USER'
COMMENT '角色编码：ADMIN、LAW_USER、USER'
AFTER email;

UPDATE sys_user
SET role_code = 'ADMIN'
WHERE username = 'admin';

