import { createParamDecorator, ExecutionContext } from '@nestjs/common';

/**
 * 取当前登录用户。守卫已经把 user 挂在 request 上了，这里只是取出来用。
 * 注意：手写 list(request: { user: User }) 会被 Nest 当成请求体传进来，
 * 必须用 @Req() 或这个装饰器，否则拿到的是 undefined。
 */
export const CurrentUser = createParamDecorator((_data: unknown, context: ExecutionContext) => {
  const request = context.switchToHttp().getRequest();
  return request.user;
});
