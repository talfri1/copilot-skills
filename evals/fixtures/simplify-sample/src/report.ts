export interface User {
  id: string;
  email: string;
  active: boolean;
}

export interface Order {
  id: string;
  userId: string;
  totalCents: number;
}

export interface OrderSummary {
  orderId: string;
  email: string;
  totalCents: number;
}

function isUserActive(user: User): boolean {
  if (user.active === true) {
    return true;
  } else {
    return false;
  }
}

export function buildOrderSummary(users: User[], orders: Order[]): OrderSummary[] {
  const results: OrderSummary[] = [];

  for (const order of orders) {
    // find the user matching order.userId
    const user = users.find((u) => u.id === order.userId);
    if (user) {
      if (isUserActive(user)) {
        // normalize the user email
        const cleanEmail = user.email.trim().toLowerCase();
        results.push({
          orderId: order.id,
          email: cleanEmail,
          totalCents: order.totalCents,
        });
      }
    }
  }

  return results;
}
