import { SetMetadata } from '@nestjs/common';

export const IS_PUBLIC_KEY = 'isPublic';

// 标在不用登录的接口上，例如登录和健康检查
export const Public = () => SetMetadata(IS_PUBLIC_KEY, true);
